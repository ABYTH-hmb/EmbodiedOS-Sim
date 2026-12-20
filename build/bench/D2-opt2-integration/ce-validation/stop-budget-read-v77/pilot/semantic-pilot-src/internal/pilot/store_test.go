// Copyright 2026 InsightOS
// SPDX-License-Identifier: Apache-2.0
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     https://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

package pilot

import (
	"database/sql"
	"path/filepath"
	"testing"
	"time"

	_ "modernc.org/sqlite"
)

func TestSQLiteStoreRestoresSkillCheckpointAndActionJournal(t *testing.T) {
	path := filepath.Join(t.TempDir(), "pilot.db")
	db, err := sql.Open("sqlite", path)
	if err != nil {
		t.Fatal(err)
	}
	store, err := NewSQLiteStore(db)
	if err != nil {
		t.Fatal(err)
	}
	now := time.Now().UTC()
	skill := SkillExecution{ID: "skill-1", RobotID: "robot-1", SkillName: "grasp-object", SkillVersion: "0.1.0", Status: SkillRunning, Input: map[string]any{"object_ref": "box-1"}, Checkpoint: map[string]any{"stage": "grasp"}, CreatedAt: now, UpdatedAt: now}
	if err := store.SaveSkillExecution(skill); err != nil {
		t.Fatal(err)
	}
	action := ActionExecution{ID: "action-1", SkillExecutionID: "skill-1", Key: "grasp:1", RequestJSON: `{"robot_id":"robot-1"}`, RobotID: "robot-1", Action: ActionRef{Type: "gripper.close", SchemaVersion: 1}, InvocationID: "invocation-1", InstanceID: "gripper-r1", Physical: true, Status: ActionRunning, StartedAt: now, UpdatedAt: now}
	if err := store.SaveAction(action); err != nil {
		t.Fatal(err)
	}
	request := AgentRequest{ExecutionID: "skill-1", DecisionKey: "decision-1", Reason: "budget exhausted", CreatedAt: now}
	if err := store.SaveAgentRequest(request); err != nil {
		t.Fatal(err)
	}
	if err := db.Close(); err != nil {
		t.Fatal(err)
	}

	reopened, err := sql.Open("sqlite", path)
	if err != nil {
		t.Fatal(err)
	}
	defer reopened.Close()
	restored, err := NewSQLiteStore(reopened)
	if err != nil {
		t.Fatal(err)
	}
	gotSkill, err := restored.GetSkillExecution("skill-1")
	if err != nil {
		t.Fatal(err)
	}
	if gotSkill.Checkpoint["stage"] != "grasp" {
		t.Fatalf("checkpoint lost: %#v", gotSkill)
	}
	gotAction, err := restored.GetAction("skill-1", "grasp:1")
	if err != nil {
		t.Fatal(err)
	}
	if gotAction.InvocationID != "invocation-1" {
		t.Fatalf("invocation lost: %#v", gotAction)
	}
	active, err := restored.ListActiveActions()
	if err != nil || len(active) != 1 {
		t.Fatalf("active: %#v %v", active, err)
	}
	gotRequest, err := restored.GetAgentRequest("skill-1", "decision-1")
	if err != nil || gotRequest.Reason != "budget exhausted" {
		t.Fatalf("request: %#v %v", gotRequest, err)
	}

	gotSkill.Status = SkillStopped
	if err := restored.SaveSkillExecution(gotSkill); err != nil {
		t.Fatal(err)
	}
	if err := restored.UpdateSkillStopOutcome(gotSkill.ID, map[string]any{"safe": true}); err != nil {
		t.Fatal(err)
	}
	withOutcome, err := restored.GetSkillExecution(gotSkill.ID)
	if err != nil || withOutcome.Status != SkillStopped {
		t.Fatalf("停止证据更新不得回退终态: execution=%#v err=%v", withOutcome, err)
	}
	if safe, _ := withOutcome.StopOutcome["safe"].(bool); !safe {
		t.Fatalf("停止证据没有原子保存: %#v", withOutcome.StopOutcome)
	}
}

func TestSkillExecutionTerminalStateDoesNotRegress(t *testing.T) {
	tests := []struct {
		name  string
		store SkillExecutionStore
	}{
		{name: "memory", store: NewMemorySkillExecutionStore()},
	}

	path := filepath.Join(t.TempDir(), "terminal.db")
	db, err := sql.Open("sqlite", path)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	sqliteStore, err := NewSQLiteStore(db)
	if err != nil {
		t.Fatal(err)
	}
	tests = append(tests, struct {
		name  string
		store SkillExecutionStore
	}{name: "sqlite", store: sqliteStore})

	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			now := time.Now().UTC()
			completed := SkillExecution{ID: "rex-terminal", RobotID: "robot-1", SkillName: "place-object",
				SkillVersion: "0.3.0", Status: SkillCompleted, Result: map[string]any{"posture": "travel"},
				CreatedAt: now, UpdatedAt: now}
			if err := test.store.SaveSkillExecution(completed); err != nil {
				t.Fatal(err)
			}
			stale := completed
			stale.Status = SkillRunning
			stale.Result = nil
			stale.UpdatedAt = now.Add(time.Second)
			if err := test.store.SaveSkillExecution(stale); err != nil {
				t.Fatal(err)
			}
			got, err := test.store.GetSkillExecution(completed.ID)
			if err != nil {
				t.Fatal(err)
			}
			if got.Status != SkillCompleted || got.Result["posture"] != "travel" {
				t.Fatalf("终态被旧快照回退: %#v", got)
			}
			recoverable, err := test.store.ListRecoverableSkillExecutions()
			if err != nil {
				t.Fatal(err)
			}
			if len(recoverable) != 0 {
				t.Fatalf("已完成执行仍被当作活动任务: %#v", recoverable)
			}
		})
	}
}

func TestPairedStopPreservesOwnerAndTerminal(t *testing.T) {
	db, err := sql.Open("sqlite", filepath.Join(t.TempDir(), "paired.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	db.SetMaxOpenConns(1)
	s, err := NewSQLiteStore(db)
	if err != nil {
		t.Fatal(err)
	}
	if !s.privateWAL {
		t.Fatal("missing private WAL")
	}
	sk := SkillExecution{ID: "s", RobotID: "a", Status: SkillRunning}
	act := ActionExecution{ID: "p", SkillExecutionID: "s", Key: "move", Status: ActionRunning, Physical: true, RobotID: "b", InstanceID: "i", InvocationID: "x"}
	if s.SaveSkillExecution(sk) != nil || s.SaveAction(act) != nil {
		t.Fatal("setup")
	}
	sk.Status = SkillStopping
	sk.UpdatedAt = time.Now().UTC()
	if s.pairStopping(sk, "p").ID != "" {
		t.Fatal("wrong owner accepted")
	}
	if v, err := s.GetSkillExecution("s"); err != nil || v.Status != SkillRunning {
		t.Fatal("missing rollback")
	}
	act.RobotID = "a"
	act.InvocationID = ""
	if s.SaveAction(act) != nil || s.pairStopping(sk, "p").ID != "" {
		t.Fatal("missing invocation was accepted")
	}
	if a, err := s.GetActionByID("p"); err != nil || a.Status != ActionRunning {
		t.Fatal("missing rollback")
	}
	act.InvocationID = "x"
	act.RequestJSON = "opaque-012345"
	latest := sk
	latest.Status = SkillRunning
	latest.Checkpoint = map[string]any{"stage": "latest"}
	if s.SaveSkillExecution(latest) != nil {
		t.Fatal("checkpoint")
	}
	if s.SaveAction(act) != nil || s.pairStopping(sk, "p").ID != "p" {
		t.Fatal("commit")
	}
	if a, err := s.GetActionByID("p"); err != nil || a.Status != ActionStopping || a.InvocationID != "x" || a.RequestJSON != act.RequestJSON {
		t.Fatal("action")
	}
	if v, err := s.GetSkillExecution("s"); err != nil || v.Status != SkillStopping || v.Checkpoint["stage"] != "latest" {
		t.Fatal("skill")
	}
	sk.Status = SkillStopped
	if s.SaveSkillExecution(sk) != nil || s.SaveAction(act) != nil {
		t.Fatal("terminal setup")
	}
	sk.Status = SkillStopping
	if s.pairStopping(sk, "p").ID != "" {
		t.Fatal("overwrote terminal")
	}
	if a, err := s.GetActionByID("p"); err != nil || a.Status != ActionRunning {
		t.Fatal("unexpected action change")
	}
	sk.ID = "second"
	sk.Status = SkillRunning
	act.ID = "other"
	act.SkillExecutionID = sk.ID
	if s.SaveSkillExecution(sk) != nil || s.SaveAction(act) != nil {
		t.Fatal("setup overlap")
	}
	sk.Status = SkillStopping
	w := s.beginPair(sk, act.ID, true)
	if w == nil {
		t.Fatal("missing reservation")
	}
	if db.Stats().InUse != 1 {
		t.Fatal("lost exclusive transaction")
	}
	w.wrote()
	sent := w.sent.Load()
	w.wrote()
	w.firstByte()
	if w.sent.Load() != sent || w.accepted.Load() < sent {
		t.Fatal("wrong handoff trace")
	}
	select {
	case <-w.done:
		t.Fatal("write raced the handoff")
	default:
	}
	w.start("stopReply")
	w.start("duplicate")
	if w.action.InvocationID != act.InvocationID || w.wait() != nil || w.wait() != nil || w.at == 0 || w.trigger != "stopReply" || w.started < w.fired {
		t.Fatal("join")
	}
	if a, err := s.GetActionByID(act.ID); err != nil || a.Status != ActionStopping {
		t.Fatal("commit missing")
	}
	if v, err := s.GetSkillExecution(sk.ID); err != nil || v.Status != SkillStopping {
		t.Fatal("commit missing skill")
	}
	sk.ID = "third"
	sk.Status = SkillRunning
	act.ID = "watchdog"
	act.SkillExecutionID = sk.ID
	if s.SaveSkillExecution(sk) != nil || s.SaveAction(act) != nil {
		t.Fatal("setup watchdog")
	}
	sk.Status = SkillStopping
	wd := s.beginPair(sk, act.ID, true)
	if wd == nil {
		t.Fatal("watchdog reservation")
	}
	select {
	case <-wd.done:
		if wd.err != nil || wd.trigger != "writerWatchdog" {
			t.Fatal("watchdog failed")
		}
	case <-time.After(time.Second):
		t.Fatal("hung writer")
	}
	sk.ID = "fourth"
	sk.Status = SkillRunning
	act.ID = "lostreply"
	act.SkillExecutionID = sk.ID
	if s.SaveSkillExecution(sk) != nil || s.SaveAction(act) != nil {
		t.Fatal("setup reply lost")
	}
	sk.Status = SkillStopping
	lost := s.beginPair(sk, act.ID, true)
	if lost == nil {
		t.Fatal("reply reservation")
	}
	lost.wrote()
	select {
	case <-lost.done:
		if lost.err != nil || lost.trigger != "replyWatchdog" {
			t.Fatal("reply guard failed")
		}
	case <-time.After(time.Second):
		t.Fatal("missing reply leaked writer")
	}
	lost.start("stopReply")
	if lost.wait() != nil || lost.trigger != "replyWatchdog" {
		t.Fatal("late duplicate")
	}
	if a, err := s.GetActionByID(act.ID); err != nil || a.Status != ActionStopping {
		t.Fatal("lost reply must not create terminal success")
	}
	var locking, journal string
	var syncLevel int
	if db.QueryRow("PRAGMA locking_mode").Scan(&locking) != nil || db.QueryRow("PRAGMA journal_mode").Scan(&journal) != nil || db.QueryRow("PRAGMA synchronous").Scan(&syncLevel) != nil ||
		locking != "exclusive" || journal != "wal" || syncLevel != 2 {
		t.Fatal("journal mode changed")
	}
}

func TestStopTraceCounters(t *testing.T) {
	db, err := sql.Open("sqlite", filepath.Join(t.TempDir(), "counter.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	db.SetMaxOpenConns(1)
	s, err := NewSQLiteStore(db)
	if err != nil {
		t.Fatal(err)
	}
	sk := SkillExecution{ID: "s", RobotID: "robot", Status: SkillRunning}
	if s.SaveSkillExecution(sk) != nil {
		t.Fatal("save")
	}
	r := &SkillRuntime{store: s}
	f := &f1Trace{"pilot", "s", map[string]int64{}}
	r.samplePilotDB(f, "s0")
	tx, err := s.db.Begin()
	if err != nil {
		t.Fatal(err)
	}
	r.samplePilotDB(f, "s1")
	if err := tx.Rollback(); err != nil {
		t.Fatal(err)
	}
	if f.At["s0InUse"] != 0 || f.At["s1InUse"] != 1 || f.At["s0Writes"] != 0 || f.At["s0SkillIn"] <= 0 || f.At["s0SkillIn"] > f.At["s0SkillOut"] || f.At["s0Tid"] <= 0 || f.At["s0CPU"] < 0 {
		t.Fatal("counter mismatch")
	}
	if state, e := s.GetSkillExecution("s"); e != nil || state.Status != SkillRunning {
		t.Fatal("state changed")
	}
}

func TestStopProfileScope(t *testing.T) {
	p := newStopProfile()
	if p.Version != 1 || p.Size != 56 || p.Class != 1 || p.Low > p.High || p.High*1000/p.Period != 150 || p.Deadline != p.Period || p.Flags != 0 || p.Reserved != 0 {
		t.Fatal("native stop profile mismatch")
	}
	f := &f1Trace{"pilot", "test", map[string]int64{}}
	if release := reserveStopThread(f); release != nil {
		release()
		t.Fatal("host must not take native schedule")
	}
	if _, ok := f.At["profileUnavailable"]; !ok {
		t.Fatal("host fallback absent")
	}
}

func TestSinglePinStopIdentityAndFallback(t *testing.T) {
	db, err := sql.Open("sqlite", filepath.Join(t.TempDir(), "one-read.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	db.SetMaxOpenConns(1)
	s, err := NewSQLiteStore(db)
	if err != nil {
		t.Fatal(err)
	}
	sk := SkillExecution{ID: "s", RobotID: "robot", Status: SkillRunning, Checkpoint: map[string]any{"stage": "latest"}}
	act := ActionExecution{ID: "a", SkillExecutionID: "s", Key: "move", Status: ActionRunning, Physical: true, RobotID: "robot", InstanceID: "i", InvocationID: "invoke"}
	if s.SaveSkillExecution(sk) != nil || s.SaveAction(act) != nil {
		t.Fatal("setup")
	}
	a := &activeSkill{actions: map[string]string{"move": "a"}}
	r := &SkillRuntime{store: s, active: map[string]*activeSkill{"s": a}, activeRobots: map[string]string{"robot": "s"}, now: time.Now,
		runner: &Runner{journal: s, activePhysical: map[string]string{"robot": "a"}}}
	f := &f1Trace{"pilot", "s", map[string]int64{}}
	reject := func(reason string) {
		stoppingBefore := a.stopping
		if w := r.pinActiveStop("s", a, f); w != nil || a.stopping != stoppingBefore || db.Stats().InUse != 0 {
			t.Fatal(reason)
		}
	}
	a.decisionCancel = func() { t.Fatal("cancel not allowed here") }
	reject("decision")
	a.decisionCancel = nil
	a.actions["extra"] = "b"
	reject("multiple actions")
	delete(a.actions, "extra")
	r.runner.activePhysical["robot"] = "foreign"
	reject("wrong owner")
	r.runner.activePhysical["robot"] = "a"
	act.RobotID = "other"
	if s.SaveAction(act) != nil {
		t.Fatal("wrong robot setup")
	}
	reject("journal mismatch")
	act.RobotID = "robot"
	if s.SaveAction(act) != nil {
		t.Fatal("restore action")
	}
	a.mu.Lock()
	reject("contended")
	a.mu.Unlock()
	w := r.pinActiveStop("s", a, f)
	if w == nil || !a.stopping || f.At["pinnedOnce"] == 0 || w.pinnedSkill.Checkpoint["stage"] != "latest" ||
		w.pinnedSkill.RobotID != "robot" || w.action.InvocationID != "invoke" || db.Stats().InUse != 1 {
		t.Fatal("missing validated snapshot")
	}
	w.wrote()
	w.start("stopReply")
	if w.wait() != nil {
		t.Fatal("commit")
	}
	state, err := s.GetSkillExecution("s")
	if err != nil || state.Status != SkillStopping || state.Checkpoint["stage"] != "latest" {
		t.Fatal("writeback")
	}
	reject("duplicate")
	a.stopping = false
	sk.Status = SkillStopped
	if s.SaveSkillExecution(sk) != nil {
		t.Fatal("terminal setup")
	}
	reject("terminal")
	sk.Status = SkillRunning
	if s.SaveSkillExecution(sk) != nil {
		t.Fatal("test stale write")
	}
	if saved, e := s.GetSkillExecution(sk.ID); e != nil || saved.Status != SkillStopped {
		t.Fatal("terminal overwritten")
	}
}

func TestStopTextPages(t *testing.T) {
	r := touchStopCode()
	if r.functions != 11 || r.pages <= 0 || r.pages > 176 || r.applied != r.pages || r.after != r.pages || r.probeErrors != 0 || r.firstErr != 0 || r.end < r.begin {
		t.Fatal(r)
	}
	f := f1Trace{"pilot", "test", map[string]int64{}}
	r.record(f)
	if f.At["textAfter"] != r.applied {
		t.Fatal("wrong receipt")
	}
	t.Log("text pages", r.pages, r.before, r.after)
}

func TestStopOneRead(t *testing.T) {
	db, err := sql.Open("sqlite", filepath.Join(t.TempDir(), "read.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	db.SetMaxOpenConns(1)
	s, err := NewSQLiteStore(db)
	if err != nil {
		t.Fatal(err)
	}
	for _, id := range []string{"left", "right"} {
		sk := SkillExecution{ID: id, RobotID: "r", Status: SkillRunning}
		if err := s.SaveSkillExecution(sk); err != nil {
			t.Fatal(err)
		}
	}
	act := ActionExecution{ID: "a", SkillExecutionID: "left", Key: "move", Status: ActionRunning, Physical: true, RobotID: "r", InstanceID: "i", InvocationID: "abc"}
	if err := s.SaveAction(act); err != nil {
		t.Fatal(err)
	}
	check := func(id, key string, ok bool) {
		t.Helper()
		var x, y, ox, oy []byte
		var k, original string
		err := s.stopSkill.QueryRow(id, SkillRunning, key).Scan(&x, &y, &k)
		if !ok {
			if err != sql.ErrNoRows {
				t.Fatalf("invalid tuple %s %s: %v", id, key, err)
			}
			return
		}
		if err != nil {
			t.Fatal(err)
		}
		if db.QueryRow("SELECT body FROM pilot_skill_executions WHERE id=? AND status=?", id, SkillRunning).Scan(&ox) != nil ||
			db.QueryRow("SELECT body,action_key FROM pilot_action_journal WHERE id=? AND skill_execution_id=?", key, id).Scan(&oy, &original) != nil ||
			string(x) != string(ox) || string(y) != string(oy) || original != k || k != "move" {
			t.Fatal("row identity or bytes changed")
		}
	}
	check("left", "a", true)
	check("left", "unknown", false)
	check("right", "a", false)
	check("missing", "a", false)
	if _, err = db.Exec("UPDATE pilot_skill_executions SET status='completed' WHERE id='left'"); err != nil {
		t.Fatal(err)
	}
	check("left", "a", false)
}

func TestStopWriterScope(t *testing.T) {
	guard := &progressWriteReceipt{}
	guard.enterNative(false)
	guard.leaveNative()
	if guard.tid != 0 {
		t.Fatal("inactive")
	}
	func() { guard.enterNative(true); defer guard.leaveNative() }()
	if guard.tid <= 0 || guard.tid != guard.endTid || guard.restored != guard.initial || guard.cpuStart < 0 || guard.cpuEnd < guard.cpuStart {
		t.Fatal("writer thread not restored")
	}
	path := filepath.Join(t.TempDir(), "narrow.db")
	db, err := sql.Open("sqlite", path)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	s, err := NewSQLiteStore(db)
	if err != nil {
		t.Fatal(err)
	}
	a := ActionExecution{ID: "p", RobotID: "bot", InvocationID: "iv", SkillExecutionID: "sk", Key: "key", Physical: true, Status: ActionAccepted}
	if progressCandidate(a, true) {
		t.Fatal("accepted")
	}
	if err = s.SaveAction(a); err != nil {
		t.Fatal(err)
	}
	a.Status = ActionRunning
	if progressCandidate(a, true) {
		t.Fatal("unbound action must use original path")
	}
	a.FrameworkTaskID = "fw-task"
	if !progressCandidate(a, true) || progressCandidate(a, false) {
		t.Fatal("selection")
	}
	a.FeedbackCursor = 3
	if err = s.SaveAction(a); err != nil {
		t.Fatal(err)
	}
	saved := progressWriteLast.Load()
	defer progressWriteLast.Store(nil)
	if !saved.done.Load() || saved.mode != 1 {
		t.Fatal("did not update")
	}
	f := f1Trace{"pilot", "sk", map[string]int64{}}
	b := a
	b.InvocationID = "other"
	progressStamp(f, saved, b)
	if len(f.At) != 0 || s.SaveAction(b) == nil {
		t.Fatal("wrong invocation accepted")
	}
	b = a
	b.Key = "other"
	if s.SaveAction(b) == nil {
		t.Fatal("wrong key")
	}
	b = a
	b.SkillExecutionID = "other"
	if s.SaveAction(b) == nil {
		t.Fatal("wrong skill")
	}
	progressStamp(f, saved, a)
	if f.At["writerMode"] != 1 || f.At["writerCount"] < 1 {
		t.Fatal(f)
	}
	back, err := s.GetActionByID(a.ID)
	if err != nil || back.FeedbackCursor != 3 || back.InvocationID != a.InvocationID {
		t.Fatal(err)
	}
	b = a
	b.Status = ActionStopped
	if err = s.SaveAction(b); err != nil {
		t.Fatal(err)
	}
	if s.SaveAction(a) == nil {
		t.Fatal("terminal overwritten")
	}
	if back, err = s.GetActionByID(b.ID); err != nil || back.Status != ActionStopped {
		t.Fatal("terminal changed")
	}
	a.ID = "fresh"
	a.Key = "fresh"
	a.InvocationID = "next"
	if err = s.SaveAction(a); err != nil || progressWriteLast.Load().mode != 2 {
		t.Fatal("first insertion", err)
	}
	if err = db.Close(); err != nil {
		t.Fatal(err)
	}
	again, err := sql.Open("sqlite", path)
	if err != nil {
		t.Fatal(err)
	}
	defer again.Close()
	other, err := NewSQLiteStore(again)
	if err != nil {
		t.Fatal(err)
	}
	if back, err = other.GetActionByID("p"); err != nil || back.Status != ActionStopped {
		t.Fatal("durable terminal", err)
	}
}
