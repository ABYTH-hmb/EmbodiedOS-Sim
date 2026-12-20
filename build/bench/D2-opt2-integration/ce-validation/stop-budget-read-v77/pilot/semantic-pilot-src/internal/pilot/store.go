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
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"golang.org/x/sys/unix"
	"os"
	"runtime"
	"sync"
	"sync/atomic"
	"time"
)

type AbilityDebugStore interface {
	GetAbilityDebug(id string) (AbilityDebugExecution, error)
	SaveAbilityDebug(execution AbilityDebugExecution) error
	ListActiveAbilityDebug() ([]AbilityDebugExecution, error)
}

// SkillExecutionStore 保存 Worker 重启所需的输入、checkpoint、终态和待处理 Agent 请求。
type SkillExecutionStore interface {
	GetSkillExecution(id string) (SkillExecution, error)
	SaveSkillExecution(execution SkillExecution) error
	UpdateSkillStopOutcome(id string, outcome map[string]any) error
	ListRecoverableSkillExecutions() ([]SkillExecution, error)
	SaveAgentRequest(request AgentRequest) error
	GetAgentRequest(executionID, decisionKey string) (AgentRequest, error)
}

type MemorySkillExecutionStore struct {
	mu       sync.RWMutex
	items    map[string]SkillExecution
	requests map[string]AgentRequest
	debug    map[string]AbilityDebugExecution
}

func NewMemorySkillExecutionStore() *MemorySkillExecutionStore {
	return &MemorySkillExecutionStore{items: make(map[string]SkillExecution), requests: make(map[string]AgentRequest),
		debug: make(map[string]AbilityDebugExecution)}
}

func (s *MemorySkillExecutionStore) GetSkillExecution(id string) (SkillExecution, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	item, ok := s.items[id]
	if !ok {
		return SkillExecution{}, ErrExecutionNotFound
	}
	return cloneSkillExecution(item), nil
}

func (s *MemorySkillExecutionStore) SaveSkillExecution(execution SkillExecution) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if current, exists := s.items[execution.ID]; exists && skillTerminal(current.Status) && current.Status != execution.Status {
		// Robot Skill 的终态必须单调。Worker 的反馈、checkpoint 或重连消息可能
		// 比终态晚到，不能让这些较旧快照把 completed/failed/stopped/interrupted
		// 回退成 running，否则心跳会重新把 Robot 标成 busy，甚至重放物理动作。
		return nil
	}
	s.items[execution.ID] = cloneSkillExecution(execution)
	return nil
}

func (s *MemorySkillExecutionStore) UpdateSkillStopOutcome(id string, outcome map[string]any) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	execution, ok := s.items[id]
	if !ok {
		return ErrExecutionNotFound
	}
	// 只合并停止证据，不用 Worker 通知携带的旧状态覆盖当前终态。
	execution.StopOutcome = cloneMap(outcome)
	s.items[id] = cloneSkillExecution(execution)
	return nil
}

func (s *MemorySkillExecutionStore) ListRecoverableSkillExecutions() ([]SkillExecution, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	result := make([]SkillExecution, 0)
	for _, item := range s.items {
		if !skillTerminal(item.Status) {
			result = append(result, cloneSkillExecution(item))
		}
	}
	return result, nil
}

func (s *MemorySkillExecutionStore) SaveAgentRequest(request AgentRequest) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.requests[request.ExecutionID+"\x00"+request.DecisionKey] = request
	return nil
}

func (s *MemorySkillExecutionStore) GetAgentRequest(executionID, decisionKey string) (AgentRequest, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	request, ok := s.requests[executionID+"\x00"+decisionKey]
	if !ok {
		return AgentRequest{}, ErrExecutionNotFound
	}
	return request, nil
}

func (s *MemorySkillExecutionStore) GetAbilityDebug(id string) (AbilityDebugExecution, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	item, ok := s.debug[id]
	if !ok {
		return AbilityDebugExecution{}, ErrExecutionNotFound
	}
	return cloneAbilityDebug(item), nil
}

func (s *MemorySkillExecutionStore) SaveAbilityDebug(execution AbilityDebugExecution) error {
	s.mu.Lock()
	s.debug[execution.ID] = cloneAbilityDebug(execution)
	s.mu.Unlock()
	return nil
}

func (s *MemorySkillExecutionStore) ListActiveAbilityDebug() ([]AbilityDebugExecution, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	result := make([]AbilityDebugExecution, 0)
	for _, item := range s.debug {
		if item.Status != "succeeded" && item.Status != "failed" && item.Status != "stopped" {
			result = append(result, cloneAbilityDebug(item))
		}
	}
	return result, nil
}

// SQLiteStore 把 Pilot 状态放进同一个 SQLite 数据库；业务内容以 JSON 保存，表只负责索引与事务。
type actionReceipt struct{ enter, marshaled, ack, size int64 }
type SQLiteStore struct {
	preparedSkill                                                  *sql.Stmt
	lastSkillWrite                                                 atomic.Pointer[actionReceipt]
	skillUpdates                                                   atomic.Int64
	preparedAction                                                 *sql.Stmt
	updateRunning                                                  *sql.Stmt
	lastReceipt                                                    atomic.Pointer[actionReceipt]
	actionSaved                                                    atomic.Int64
	lastSkillEnter, lastSkillExit, lastActionEnter, lastActionExit atomic.Int64
	writeBusy                                                      atomic.Int64
	privateWAL                                                     bool
	stopSkill, stopAction                                          *sql.Stmt
	db                                                             *sql.DB
}

func NewSQLiteStore(db *sql.DB) (*SQLiteStore, error) {
	if db.Stats().MaxOpenConnections == 0 {
		db.SetMaxOpenConns(1)
	}
	if db.Stats().MaxOpenConnections != 1 {
		return nil, errors.New("private pilot needs one connection")
	}
	var locking string
	if err := db.QueryRow("PRAGMA locking_mode=EXCLUSIVE").Scan(&locking); err != nil {
		return nil, err
	}
	if locking != "exclusive" {
		return nil, errors.New("pilot lock mode not exclusive")
	}
	var mode string
	var syncMode int
	if err := db.QueryRow("PRAGMA journal_mode=WAL").Scan(&mode); err != nil {
		return nil, err
	}
	if mode != "wal" {
		return nil, fmt.Errorf("pilot journal mode %q", mode)
	}
	if _, err := db.Exec("PRAGMA synchronous=FULL"); err != nil {
		return nil, err
	}
	if err := db.QueryRow("PRAGMA synchronous").Scan(&syncMode); err != nil {
		return nil, err
	}
	if syncMode != 2 {
		return nil, errors.New("pilot sync mode mismatch")
	}
	f, err := os.OpenFile("/tmp/embodied-ability-stop-db.jsonl", os.O_APPEND|os.O_WRONLY|os.O_CREATE, 0600)
	if err != nil {
		return nil, err
	}
	err = json.NewEncoder(f).Encode(map[string]any{"part": "pilot", "locking": locking, "journal": mode, "synchronous": syncMode})
	_ = f.Close()
	if err != nil {
		return nil, err
	}
	store := &SQLiteStore{db: db}
	statements := []string{
		`CREATE TABLE IF NOT EXISTS pilot_action_journal (
			id TEXT PRIMARY KEY,
			skill_execution_id TEXT NOT NULL,
			action_key TEXT NOT NULL,
			body BLOB NOT NULL,
			UNIQUE(skill_execution_id, action_key)
		)`,
		`CREATE TABLE IF NOT EXISTS pilot_skill_executions (
			id TEXT PRIMARY KEY,
			status TEXT NOT NULL,
			body BLOB NOT NULL
		)`,
		`CREATE TABLE IF NOT EXISTS pilot_agent_requests (
			execution_id TEXT NOT NULL,
			decision_key TEXT NOT NULL,
			body BLOB NOT NULL,
			PRIMARY KEY(execution_id, decision_key)
		)`,
	}
	statements = append(statements, "CREATE TABLE IF NOT EXISTS pilot_ability_debug ("+
		"id TEXT PRIMARY KEY, status TEXT NOT NULL, body BLOB NOT NULL)")
	for _, statement := range statements {
		if _, err := db.ExecContext(context.Background(), statement); err != nil {
			return nil, fmt.Errorf("initialize pilot store: %w", err)
		}
	}
	if err := db.QueryRow("PRAGMA locking_mode").Scan(&locking); err != nil {
		return nil, err
	}
	store.privateWAL = locking == "exclusive" && mode == "wal" && syncMode == 2
	if !store.privateWAL {
		return nil, errors.New("pilot private journal check failed")
	}
	var prepErr error
	store.stopSkill, prepErr = db.Prepare(stopSkillRead)
	if prepErr != nil {
		return nil, prepErr
	}
	store.stopAction, prepErr = db.Prepare(stopActionRead)
	if prepErr != nil {
		_ = store.stopSkill.Close()
		return nil, prepErr
	}
	store.updateRunning, prepErr = db.Prepare("UPDATE pilot_action_journal SET body=? WHERE id=? AND skill_execution_id=? AND action_key=? AND json_extract(CAST(body AS TEXT),'$.InvocationID')=? AND json_extract(CAST(body AS TEXT),'$.Status') IN ('accepted','running')")
	if prepErr != nil {
		_ = store.stopSkill.Close()
		_ = store.stopAction.Close()
		return nil, prepErr
	}
	store.preparedAction, prepErr = db.Prepare(`INSERT INTO pilot_action_journal(id,skill_execution_id,action_key,body)
		VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body`)
	if prepErr != nil {
		_ = store.stopSkill.Close()
		_ = store.stopAction.Close()
		return nil, prepErr
	}
	store.preparedSkill, prepErr = db.Prepare(`INSERT INTO pilot_skill_executions(id,status,body) VALUES(?,?,?)
		ON CONFLICT(id) DO UPDATE SET status=excluded.status, body=excluded.body
		WHERE pilot_skill_executions.status NOT IN ('completed','failed','stopped','interrupted')
		   OR pilot_skill_executions.status=excluded.status`)
	if prepErr != nil {
		_ = store.preparedAction.Close()
		_ = store.stopAction.Close()
		_ = store.stopSkill.Close()
		return nil, prepErr
	}
	return store, nil
}

func (s *SQLiteStore) GetAction(skillExecutionID, key string) (ActionExecution, error) {
	return scanAction(s.db.QueryRow(`SELECT body FROM pilot_action_journal WHERE skill_execution_id=? AND action_key=?`, skillExecutionID, key))
}

func (s *SQLiteStore) GetActionByID(id string) (ActionExecution, error) {
	return scanAction(s.db.QueryRow(`SELECT body FROM pilot_action_journal WHERE id=?`, id))
}

func scanAction(row *sql.Row) (ActionExecution, error) {
	var body []byte
	if err := row.Scan(&body); err != nil {
		if errors.Is(err, sql.ErrNoRows) {
			return ActionExecution{}, errJournalRecordNotFound
		}
		return ActionExecution{}, err
	}
	var execution ActionExecution
	if err := json.Unmarshal(body, &execution); err != nil {
		return ActionExecution{}, err
	}
	return execution, nil
}

func (s *SQLiteStore) SaveAction(execution ActionExecution) error {
	now := time.Now().UnixNano()
	s.lastActionEnter.Store(now)
	s.writeBusy.Add(1)
	defer func() {
		s.lastActionExit.Store(time.Now().UnixNano())
		s.writeBusy.Add(-1)
	}()

	body, err := json.Marshal(execution)
	if err != nil {
		return err
	}
	marshaled := time.Now().UnixNano()
	if progressCandidate(execution, s.privateWAL) {
		err = s.updateRunningAction(execution, body)
	} else {
		_, err = s.preparedAction.Exec(
			execution.ID, execution.SkillExecutionID, execution.Key, body)

	}
	if err == nil {
		s.lastReceipt.Store(&actionReceipt{now, marshaled, time.Now().UnixNano(), int64(len(body))})
		s.actionSaved.Add(1)
	}
	return err
}

func (s *SQLiteStore) ListActiveActions() ([]ActionExecution, error) {
	rows, err := s.db.Query(`SELECT body FROM pilot_action_journal`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var result []ActionExecution
	for rows.Next() {
		var body []byte
		if err := rows.Scan(&body); err != nil {
			return nil, err
		}
		var item ActionExecution
		if err := json.Unmarshal(body, &item); err != nil {
			return nil, err
		}
		if !actionTerminal(item.Status) {
			result = append(result, item)
		}
	}
	return result, rows.Err()
}

func (s *SQLiteStore) GetSkillExecution(id string) (SkillExecution, error) {
	var body []byte
	if err := s.db.QueryRow(`SELECT body FROM pilot_skill_executions WHERE id=?`, id).Scan(&body); err != nil {
		if errors.Is(err, sql.ErrNoRows) {
			return SkillExecution{}, ErrExecutionNotFound
		}
		return SkillExecution{}, err
	}
	var execution SkillExecution
	if err := json.Unmarshal(body, &execution); err != nil {
		return SkillExecution{}, err
	}
	return execution, nil
}

func (s *SQLiteStore) SaveSkillExecution(execution SkillExecution) error {
	now := time.Now().UnixNano()
	s.lastSkillEnter.Store(now)
	s.writeBusy.Add(1)
	defer func() {
		s.lastSkillExit.Store(time.Now().UnixNano())
		s.writeBusy.Add(-1)
	}()

	body, err := json.Marshal(execution)
	if err != nil {
		return err
	}
	marshaled := time.Now().UnixNano()
	_, err = s.preparedSkill.Exec(execution.ID, execution.Status, body)
	if err == nil {
		s.lastSkillWrite.Store(&actionReceipt{now, marshaled, time.Now().UnixNano(), int64(len(body))})
		s.skillUpdates.Add(1)
	}
	return err
}

func (s *SQLiteStore) UpdateSkillStopOutcome(id string, outcome map[string]any) error {
	body, err := json.Marshal(outcome)
	if err != nil {
		return err
	}
	// json_set 由 SQLite 在一条语句内只修改 StopOutcome。并发 Stop 即使已经
	// 把 status/body 写成 stopped，本通知也不会把旧的 stopping 快照写回。
	result, err := s.db.Exec(
		`UPDATE pilot_skill_executions SET body=json_set(body, ?, json(?)) WHERE id=?`,
		"$.StopOutcome", string(body), id,
	)
	if err != nil {
		return err
	}
	affected, affectedErr := result.RowsAffected()
	if affectedErr != nil || affected == 0 {
		return ErrExecutionNotFound
	}
	return nil
}

func (s *SQLiteStore) ListRecoverableSkillExecutions() ([]SkillExecution, error) {
	rows, err := s.db.Query(`SELECT body FROM pilot_skill_executions WHERE status NOT IN ('completed','failed','stopped','interrupted')`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var result []SkillExecution
	for rows.Next() {
		var body []byte
		if err := rows.Scan(&body); err != nil {
			return nil, err
		}
		var item SkillExecution
		if err := json.Unmarshal(body, &item); err != nil {
			return nil, err
		}
		result = append(result, item)
	}
	return result, rows.Err()
}

func (s *SQLiteStore) SaveAgentRequest(request AgentRequest) error {
	body, err := json.Marshal(request)
	if err != nil {
		return err
	}
	_, err = s.db.Exec(`INSERT INTO pilot_agent_requests(execution_id,decision_key,body) VALUES(?,?,?)
		ON CONFLICT(execution_id,decision_key) DO UPDATE SET body=excluded.body`, request.ExecutionID, request.DecisionKey, body)
	return err
}

func (s *SQLiteStore) GetAgentRequest(executionID, decisionKey string) (AgentRequest, error) {
	var body []byte
	if err := s.db.QueryRow(`SELECT body FROM pilot_agent_requests WHERE execution_id=? AND decision_key=?`, executionID, decisionKey).Scan(&body); err != nil {
		return AgentRequest{}, err
	}
	var request AgentRequest
	if err := json.Unmarshal(body, &request); err != nil {
		return AgentRequest{}, err
	}
	return request, nil
}

func (s *SQLiteStore) GetAbilityDebug(id string) (AbilityDebugExecution, error) {
	var body []byte
	if err := s.db.QueryRow("SELECT body FROM pilot_ability_debug WHERE id=?", id).Scan(&body); err != nil {
		if errors.Is(err, sql.ErrNoRows) {
			return AbilityDebugExecution{}, ErrExecutionNotFound
		}
		return AbilityDebugExecution{}, err
	}
	var execution AbilityDebugExecution
	if err := json.Unmarshal(body, &execution); err != nil {
		return AbilityDebugExecution{}, err
	}
	return execution, nil
}

func (s *SQLiteStore) SaveAbilityDebug(execution AbilityDebugExecution) error {
	body, err := json.Marshal(execution)
	if err != nil {
		return err
	}
	_, err = s.db.Exec("INSERT INTO pilot_ability_debug(id,status,body) VALUES(?,?,?) "+
		"ON CONFLICT(id) DO UPDATE SET status=excluded.status, body=excluded.body", execution.ID, execution.Status, body)
	return err
}

func (s *SQLiteStore) ListActiveAbilityDebug() ([]AbilityDebugExecution, error) {
	rows, err := s.db.Query("SELECT body FROM pilot_ability_debug WHERE status NOT IN ('succeeded','failed','stopped')")
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var result []AbilityDebugExecution
	for rows.Next() {
		var body []byte
		if err := rows.Scan(&body); err != nil {
			return nil, err
		}
		var item AbilityDebugExecution
		if err := json.Unmarshal(body, &item); err != nil {
			return nil, err
		}
		result = append(result, item)
	}
	return result, rows.Err()
}

func cloneSkillExecution(source SkillExecution) SkillExecution {
	result := source
	result.Input = cloneMap(source.Input)
	result.Checkpoint = cloneMap(source.Checkpoint)
	result.FeedbackCursors = make(map[string]int64, len(source.FeedbackCursors))
	for key, value := range source.FeedbackCursors {
		result.FeedbackCursors[key] = value
	}
	result.Result = cloneMap(source.Result)
	result.Error = cloneMap(source.Error)
	result.StopOutcome = cloneMap(source.StopOutcome)
	return result
}

func skillTerminal(status SkillExecutionStatus) bool {
	return status == SkillCompleted || status == SkillFailed || status == SkillStopped || status == SkillInterrupted
}

// The exclusive database has one connection. Its transaction pins the current
// skill and action until writeback. Reserve the sole connection without an
// UPDATE on the brake path. Check BOTH original byte strings at writeback.
const stopSkillRead = `
SELECT s.body, a.body, a.action_key
FROM pilot_skill_executions AS s JOIN pilot_action_journal AS a
 ON a.skill_execution_id=s.id
WHERE s.id=?1 AND s.status=?2 AND a.id=?3 AND a.skill_execution_id=?1`
const stopActionRead = `
SELECT body,action_key FROM pilot_action_journal
WHERE id=?1 AND skill_execution_id=?2`

type pairedWrite struct {
	scanCPU              int64
	pinnedSkill          SkillExecution
	action               ActionExecution
	done                 chan struct{}
	at                   int64
	once                 sync.Once
	sent, accepted       atomic.Int64
	trigger              string
	fired, started       int64
	commit               func()
	begun, first, second int64
	err                  error
	overlap              bool
}

func (w *pairedWrite) wrote()     { w.sent.CompareAndSwap(0, time.Now().UnixNano()) }
func (w *pairedWrite) firstByte() { w.accepted.CompareAndSwap(0, time.Now().UnixNano()) }
func (w *pairedWrite) start(trigger string) {
	w.once.Do(func() {
		w.fired = time.Now().UnixNano()
		w.trigger = trigger
		go w.commit()
	})
}
func (w *pairedWrite) wait() error { w.start("joined"); <-w.done; return w.err }

// pairStopping writes the same two stopping snapshots in one FULL transaction.
// Only a locked, identity-matched, live pair may overlap checked braking. Leave the
// original separate stop paths in charge. Never send a physical command here.
func (s *SQLiteStore) pairStopping(skill SkillExecution, id string) ActionExecution {
	w := s.beginPair(skill, id, false)
	if w == nil || w.wait() != nil {
		return ActionExecution{}
	}
	return w.action
}
func (s *SQLiteStore) beginPair(skill SkillExecution, id string, overlap bool) *pairedWrite {
	var none *pairedWrite
	if skill.Status != SkillStopping || skill.RobotID == "" || skill.ID == "" || id == "" {
		return none
	}
	if !s.privateWAL || s.db.Stats().MaxOpenConnections != 1 {
		return none
	}
	tx, err := s.db.Begin()
	if err != nil {
		return none
	}
	handed := false
	defer func() {
		if !handed {
			_ = tx.Rollback()
		}
	}()
	begun := time.Now().UnixNano()
	var originalSkill, originalAction []byte
	var key string
	scanStart := progressCPU()
	err = tx.Stmt(s.stopSkill).QueryRow(skill.ID, SkillRunning, id).Scan(&originalSkill, &originalAction, &key)
	if err != nil {
		return none
	}
	first := time.Now().UnixNano()
	second := first
	scanCPU := progressCPU() - scanStart

	var latest SkillExecution
	var check ActionExecution
	if json.Unmarshal(originalSkill, &latest) != nil || json.Unmarshal(originalAction, &check) != nil {
		return none
	}
	if latest.ID != skill.ID || latest.RobotID != skill.RobotID || latest.Status != SkillRunning ||
		check.Status != ActionRunning || check.ID != id || check.InvocationID == "" || check.InstanceID == "" ||
		check.SkillExecutionID != skill.ID || check.RobotID != skill.RobotID || key == "" || check.Key != key ||
		!check.Physical {
		return none
	}
	latest.Status = SkillStopping
	latest.UpdatedAt = skill.UpdatedAt
	check.Status = ActionStopping
	check.UpdatedAt = skill.UpdatedAt
	// Marshal in Go while the writer has exclusive ownership. Later DB
	// operations see immutable byte slices even if feedback arrives.
	newSkill, err := json.Marshal(latest)
	if err != nil {
		return none
	}
	newAction, err := json.Marshal(check)
	if err != nil {
		return none
	}
	w := &pairedWrite{scanCPU: scanCPU, pinnedSkill: latest, action: check, done: make(chan struct{}), overlap: overlap, begun: begun, first: first, second: second}
	persist := func() error {
		defer tx.Rollback()
		res, e := tx.Exec("UPDATE pilot_skill_executions SET status=?,body=? WHERE id=? AND status=? AND CAST(body AS BLOB)=?",
			SkillStopping, newSkill, latest.ID, SkillRunning, originalSkill)
		if e != nil {
			return e
		}
		if n, e := res.RowsAffected(); e != nil || n != 1 {
			return errors.New("stop skill snapshot mismatch")
		}
		var raw []byte
		e = tx.QueryRow("UPDATE pilot_action_journal SET body=? WHERE id=? AND skill_execution_id=? AND action_key=? AND CAST(body AS BLOB)=? RETURNING body",
			newAction, id, latest.ID, key, originalAction).Scan(&raw)
		if e != nil {
			return e
		}
		if string(raw) != string(newAction) {
			return errors.New("stop journal readback mismatch")
		}
		return tx.Commit()
	}
	w.commit = func() {
		w.started = time.Now().UnixNano()
		w.err = persist()
		w.at = time.Now().UnixNano()
		close(w.done)
	}
	handed = true
	if overlap {
		// A TCP write is not a brake receipt. On a single vCPU, starting
		// WAL work from WroteRequest can preempt the receiving process.
		// Keep the original no-send guard. After handoff, cap occupancy
		// at one default action polling interval, even on a lost reply.
		time.AfterFunc(20*time.Millisecond, func() {
			if w.sent.Load() == 0 {
				w.start("writerWatchdog")
			}
		})
		time.AfterFunc(200*time.Millisecond, func() { w.start("replyWatchdog") })
	} else {
		w.start("local")
		_ = w.wait()
	}
	return w
}

var managedWriter = func() bool { _, err := os.Stat("/dev/embodied"); return err == nil }()

func progressCPU() int64 {
	var ts unix.Timespec
	if unix.ClockGettime(unix.CLOCK_THREAD_CPUTIME_ID, &ts) != nil {
		return -1
	}
	return ts.Nano()
}
func progressNice() int64 {
	n, err := unix.Getpriority(unix.PRIO_PROCESS, 0)
	if err != nil {
		return 99
	}
	return int64(20 - n)
}
func (p *progressWriteReceipt) enterNative(native bool) {
	if !native {
		return
	}
	runtime.LockOSThread()
	p.tid = int64(unix.Gettid())
	p.initial = progressNice()
	if p.initial == 0 && unix.Setpriority(unix.PRIO_PROCESS, 0, -5) == nil {
		p.modified = 1
	}
	p.active = progressNice()
	p.cpuStart = progressCPU()
}
func (p *progressWriteReceipt) leaveNative() {
	if p.tid == 0 {
		return
	}
	p.cpuEnd = progressCPU()
	p.endTid = int64(unix.Gettid())
	if p.modified == 1 && unix.Setpriority(unix.PRIO_PROCESS, 0, int(p.initial)) != nil {
		p.modified = -1
	}
	p.restored = progressNice()
	if p.restored == p.initial && p.modified >= 0 {
		runtime.UnlockOSThread()
	}
}

type progressWriteReceipt struct {
	tid, endTid, initial, modified, active, restored, cpuStart, cpuEnd int64
	action, invocation, skill                                          string
	status                                                             ActionStatus
	done                                                               atomic.Bool
	start, finishAt, count, bytes, waitBefore, waitAfter, mode         int64
}

var progressWriteLast atomic.Pointer[progressWriteReceipt]
var progressWriteCount atomic.Int64

func progressCandidate(a ActionExecution, device bool) bool {
	return device && a.Physical && a.Status == ActionRunning && a.FrameworkTaskID != "" && a.Key != "" && a.ID != "" && a.SkillExecutionID != "" && a.RobotID != "" && a.InvocationID != ""
}
func (s *SQLiteStore) updateRunningAction(a ActionExecution, b []byte) error {
	p := &progressWriteReceipt{skill: a.SkillExecutionID, action: a.ID, invocation: a.InvocationID, status: a.Status, bytes: int64(len(b)), waitBefore: int64(s.db.Stats().WaitDuration)}
	p.enterNative(managedWriter)
	p.start = time.Now().UnixNano()
	progressWriteLast.Store(p)
	defer func() {
		p.finishAt = time.Now().UnixNano()
		p.leaveNative()
		p.waitAfter = int64(s.db.Stats().WaitDuration)
		p.done.Store(true)
	}()
	result, err := s.updateRunning.Exec(b, a.ID, a.SkillExecutionID, a.Key, a.InvocationID)
	if err != nil {
		return err
	}
	n, err := result.RowsAffected()
	if err != nil {
		return err
	}
	if n == 1 {
		p.mode = 1
		p.count = progressWriteCount.Add(1)
		return nil
	}
	// Preserve creation for first-time callers. A conflicting or terminal
	// row must never be overwritten by an old running result.
	if n != 0 {
		return errors.New("invalid running update count")
	}
	_, err = s.db.Exec("INSERT INTO pilot_action_journal(id,skill_execution_id,action_key,body) VALUES(?,?,?,?)", a.ID, a.SkillExecutionID, a.Key, b)
	if err == nil {
		p.mode = 2
	}
	return err
}
func progressStamp(f f1Trace, p *progressWriteReceipt, a ActionExecution) {
	if p == nil || !p.done.Load() || p.skill != f.ID || p.action != a.ID || p.invocation != a.InvocationID || a.ID == "" || a.InvocationID == "" {
		return
	}
	f.At["writerMatchedAtEntry"] = 1
	f.At["writerStart"] = p.start
	f.At["writerEnd"] = p.finishAt
	f.At["writerBytes"] = p.bytes
	f.At["writerMode"] = p.mode
	f.At["writerCount"] = p.count
	f.At["writerWaitNS"] = p.waitAfter - p.waitBefore
	f.At["writerTID"] = p.tid
	f.At["writerReturnTID"] = p.endTid
	f.At["writerStartNice"] = p.initial
	f.At["writerBoost"] = p.active
	f.At["writerChanged"] = p.modified
	f.At["writerRestored"] = p.restored
	f.At["writerCPUStart"] = p.cpuStart
	f.At["writerCPUEnd"] = p.cpuEnd
}
