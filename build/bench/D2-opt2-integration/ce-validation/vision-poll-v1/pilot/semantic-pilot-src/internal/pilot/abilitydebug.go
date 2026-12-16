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
	"errors"
	"sync"
	"time"
)

import (
	"encoding/json"
	"os"
	"syscall"
	"unsafe"
)

type captureSignal struct{ done chan struct{} }

var captureEvents sync.Map
var visionTimes sync.Map

func stampVision(id, key string) {
	value, ok := visionTimes.Load(id)
	if !ok {
		return
	}
	var ts syscall.Timespec
	_, _, err := syscall.Syscall(syscall.SYS_CLOCK_GETTIME, 1, uintptr(unsafe.Pointer(&ts)), 0)
	if err == 0 {
		value.(*sync.Map).Store(key, ts.Nano())
	}
}
func finishVision(id string) {
	if v, ok := captureEvents.LoadAndDelete(id); ok {
		close(v.(*captureSignal).done)
	}
	value, ok := visionTimes.LoadAndDelete(id)
	if !ok {
		return
	}
	trace := map[string]any{"invocation": id}
	value.(*sync.Map).Range(func(k, v any) bool { trace[k.(string)] = v; return true })
	if f, e := os.OpenFile("/tmp/embodied-ability-pilot-vision.jsonl", os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0600); e == nil {
		_ = json.NewEncoder(f).Encode(trace)
		_ = f.Close()
	}
}

type AbilityDebugExecution struct {
	ID                string            `json:"id"`
	RobotID           string            `json:"robot_id"`
	AbilityInstanceID string            `json:"ability_instance_id"`
	TaskName          string            `json:"task_name"`
	InvocationID      string            `json:"invocation_id"`
	FrameworkTaskID   string            `json:"framework_task_id,omitempty"`
	Status            string            `json:"status"`
	Input             map[string]any    `json:"input,omitempty"`
	Feedback          []AbilityFeedback `json:"feedback,omitempty"`
	Observations      []map[string]any  `json:"observations,omitempty"`
	Result            map[string]any    `json:"result,omitempty"`
	Error             map[string]any    `json:"error,omitempty"`
	Revision          int64             `json:"revision"`
	StartedAt         time.Time         `json:"started_at"`
	UpdatedAt         time.Time         `json:"updated_at"`
}

type AbilityDebugEventSink func(AbilityDebugExecution)

// AbilityDebugService 只在 Pilot 本地调试当前 Robot 的精确 Ability 实例。
// StartTask 连接结果未知时不会重试；恢复只查询既有 invocation。
type AbilityDebugService struct {
	RobotID   string
	Allowed   bool
	Client    AbilityClient
	Store     AbilityDebugStore
	RobotBusy func(string) bool
	Events    AbilityDebugEventSink
	Interval  time.Duration

	mu     sync.Mutex
	active map[string]context.CancelFunc
}

func NewAbilityDebugService(robotID string, allowed bool, client AbilityClient, store AbilityDebugStore) *AbilityDebugService {
	return &AbilityDebugService{RobotID: robotID, Allowed: allowed, Client: client, Store: store,
		Interval: 200 * time.Millisecond, active: make(map[string]context.CancelFunc)}
}

func (s *AbilityDebugService) Start(ctx context.Context, request AbilityDebugExecution) (AbilityDebugExecution, error) {
	if !s.Allowed {
		return request, errors.New("RobotDeployment 未允许 Ability 调试")
	}
	if request.ID == "" || request.AbilityInstanceID == "" || request.TaskName == "" {
		return request, errors.New("Ability debug id、instance 和 task 必填")
	}
	if request.RobotID != "" && request.RobotID != s.RobotID {
		return request, ErrRobotNotFound
	}
	request.RobotID = s.RobotID
	if request.TaskName == "CaptureRGBD" || request.TaskName == "LocateObject" {
		visionTimes.LoadOrStore(request.ID, &sync.Map{})
		stampVision(request.ID, "start")
	}
	if existing, err := s.Store.GetAbilityDebug(request.ID); err == nil {
		return existing, nil
	}

	// A LocateObject tied to an in-flight RGBD debug invocation may wait
	// for its own producer. No task starts until the normal busy checks pass.
	if request.TaskName == "LocateObject" {
		if ref, ok := request.Input["pending_capture_ref"].(map[string]any); ok {
			id, _ := ref["invocation_id"].(string)
			if id == "" || id == request.ID {
				return request, ErrRobotBusy
			}
			if sig, ok := captureEvents.Load(id); ok {
				select {
				case <-ctx.Done():
					return request, ctx.Err()
				case <-time.After(10 * time.Second):
					return request, ErrRobotBusy
				case <-sig.(*captureSignal).done:
				}
			}
			stampVision(request.ID, "producer_ready")
			for {
				producer, err := s.Store.GetAbilityDebug(id)
				if err != nil || producer.TaskName != "CaptureRGBD" || producer.RobotID != s.RobotID || producer.InvocationID != id {
					return request, ErrRobotBusy
				}
				if producer.Status == "succeeded" {
					items, ok := producer.Result["artifact_candidates"].([]any)
					if !ok {
						return request, ErrRobotBusy
					}
					var depth map[string]any
					for _, item := range items {
						v, ok := item.(map[string]any)
						if !ok || v["sensor_id"] != "camera.depth" {
							continue
						}
						if depth != nil || v["candidate_id"] == nil || v["sequence"] == nil || v["generation"] != ref["generation"] {
							return request, ErrRobotBusy
						}
						depth = v
					}
					if depth == nil || request.Input["capture_ref"] != nil {
						return request, ErrRobotBusy
					}
					delete(request.Input, "pending_capture_ref")
					request.Input["capture_ref"] = map[string]any{"invocation_id": id, "sequence": depth["sequence"], "candidate_id": depth["candidate_id"]}
					break
				}
				return request, ErrRobotBusy
			}
		}
	}

	s.mu.Lock()
	if s.busyLocked() || (s.RobotBusy != nil && s.RobotBusy(s.RobotID)) {
		s.mu.Unlock()
		return request, ErrRobotBusy
	}
	now := time.Now().UTC()
	request.InvocationID = request.ID
	request.Status = "starting"
	request.Revision = 1
	request.StartedAt = now
	request.UpdatedAt = now
	if request.Input == nil {
		request.Input = make(map[string]any)
	}
	request.Input["invocation_id"] = request.InvocationID
	request.Input["robot_id"] = request.RobotID
	stampVision(request.ID, "before_save")
	if err := s.Store.SaveAbilityDebug(request); err != nil {
		s.mu.Unlock()
		return request, err
	}
	if request.TaskName == "CaptureRGBD" {
		captureEvents.Store(request.ID, &captureSignal{make(chan struct{})})
	}
	s.mu.Unlock()
	stampVision(request.ID, "after_save")
	s.report(request)
	stampVision(request.ID, "before_framework")

	startCtx := visionDebugContext(ctx, request.TaskName)
	var completion *captureCompletion
	if request.TaskName == "CaptureRGBD" {
		completion = &captureCompletion{id: request.InvocationID, instance: request.AbilityInstanceID}
		startCtx = context.WithValue(startCtx, captureCompletionKey{}, completion)
	}
	task, err := s.Client.StartTask(startCtx, request.AbilityInstanceID, request.TaskName, request.Input)
	if err != nil {
		var rejected *AbilityStartRejectedError
		if errors.As(err, &rejected) {
			request.Status = "failed"
			request.Error = map[string]any{"code": "ABILITY_START_REJECTED", "message": err.Error()}
		} else if state, reconcileErr := s.Client.GetExecution(ctx, request.AbilityInstanceID, request.InvocationID, 0); reconcileErr == nil && confirmedAbilityTerminal(state.Status) {
			request = applyDebugState(request, state)
		} else {
			request.Status = "interrupted"
			request.Error = map[string]any{"code": "ABILITY_START_UNCONFIRMED", "message": err.Error()}
		}
		request.Revision++
		request.UpdatedAt = time.Now().UTC()
		_ = s.Store.SaveAbilityDebug(request)
		s.report(request)
		return request, err
	}
	stampVision(request.ID, "framework_return")
	// A successful read-only capture can already be terminal when StartTask
	// returns. Persist the starting -> succeeded edge once, only for this ID.
	if store, ok := s.Store.(*SQLiteStore); ok && completion != nil && completion.valid && ctx.Err() == nil &&
		request.Status == "starting" && request.TaskName == "CaptureRGBD" && request.InvocationID == request.ID &&
		completion.id == request.ID && completion.instance == request.AbilityInstanceID &&
		task.TaskID != "" && task.TaskID == completion.frameworkID && completion.state.Status == "succeeded" {
		stampVision(request.ID, "query")
		stampVision(request.ID, "framework_completion_used")
		terminal := applyDebugState(request, completion.state)
		terminal.FrameworkTaskID = task.TaskID
		terminal.Revision++
		terminal.UpdatedAt = time.Now().UTC()
		stampVision(request.ID, "query_return")
		stampVision(request.ID, "before_terminal_save")
		committed, saveErr := store.commitCapturedFrame(request, terminal)
		stampVision(request.ID, "after_terminal_save")
		if saveErr != nil {
			return request, saveErr
		}
		if !committed {
			// The current state wins. Never send StartTask again.
			current, readErr := store.GetAbilityDebug(request.ID)
			if readErr != nil {
				return request, readErr
			}
			if current.Status == "starting" {
				return current, errors.New("camera revision changed")
			}
			if abilityDebugTerminal(current.Status) {
				finishVision(current.ID)
			}
			return current, nil
		}
		stampVision(request.ID, "terminal_cas")
		finishVision(request.ID)
		s.report(terminal)
		return cloneAbilityDebug(terminal), nil
	}
	request.FrameworkTaskID = task.TaskID
	request.Status = "running"
	request.Revision++
	request.UpdatedAt = time.Now().UTC()
	if err := s.Store.SaveAbilityDebug(request); err != nil {
		return request, err
	}
	s.report(request)
	stampVision(request.ID, "monitor")
	s.startMonitorWithCompletion(request.ID, completion)
	return cloneAbilityDebug(request), nil
}

func (s *AbilityDebugService) Get(id string) (AbilityDebugExecution, error) {
	return s.Store.GetAbilityDebug(id)
}

func (s *AbilityDebugService) Stop(ctx context.Context, id, reason string) (AbilityDebugExecution, error) {
	execution, err := s.Store.GetAbilityDebug(id)
	if err != nil {
		return execution, err
	}
	// An interrupted stop still owns the robot. Allow an explicit retry to
	// obtain fresh stop evidence from the original Ability invocation.
	if abilityDebugTerminal(execution.Status) && execution.Status != "interrupted" {
		return execution, nil
	}
	execution.Status = "stopping"
	execution.Revision++
	execution.UpdatedAt = time.Now().UTC()
	_ = s.Store.SaveAbilityDebug(execution)
	s.report(execution)
	state, err := s.Client.StopExecution(ctx, execution.AbilityInstanceID, execution.InvocationID, reason)
	if err != nil {
		execution.Status = "interrupted"
		execution.Error = map[string]any{"code": "STOP_UNCONFIRMED", "message": err.Error()}
	} else {
		execution = applyDebugState(execution, state)
		if execution.Status != "stopped" {
			execution.Status = "interrupted"
			execution.Error = map[string]any{"code": "STOP_UNCONFIRMED", "message": "Ability 未返回 stopped 证据"}
		}
	}
	execution.Revision++
	execution.UpdatedAt = time.Now().UTC()
	_ = s.Store.SaveAbilityDebug(execution)
	s.cancelMonitor(id)
	s.report(execution)
	return cloneAbilityDebug(execution), err
}

// Recover 只恢复 GetExecution 轮询，不调用业务 Task start。
func (s *AbilityDebugService) Recover() error {
	items, err := s.Store.ListActiveAbilityDebug()
	if err != nil {
		return err
	}
	for _, item := range items {
		s.report(item)
		if item.Status != "interrupted" {
			s.startMonitor(item.ID)
		}
	}
	return nil
}

// ReportCurrent 在 Pilot 重新连接 Server 后补发仍占用 Robot 的调试状态。
func (s *AbilityDebugService) ReportCurrent() error {
	items, err := s.Store.ListActiveAbilityDebug()
	if err != nil {
		return err
	}
	for _, item := range items {
		s.report(item)
	}
	return nil
}

func (s *AbilityDebugService) startMonitor(id string) {
	s.startMonitorWithCompletion(id, nil)
}
func (s *AbilityDebugService) startMonitorWithCompletion(id string, completion *captureCompletion) {
	s.mu.Lock()
	if _, exists := s.active[id]; exists {
		s.mu.Unlock()
		return
	}
	ctx, cancel := context.WithCancel(context.Background())
	s.active[id] = cancel
	s.mu.Unlock()
	if completion != nil && completion.valid {
		ctx = context.WithValue(ctx, captureCompletionKey{}, completion)
	}
	go s.monitor(ctx, id)
}

// The expiring source frame is shared by CaptureRGBD, LocateObject and
// the subsequent planner submission. Only bring forward two status reads.
type visionStatusRead struct{}

func visionDebugContext(ctx context.Context, task string) context.Context {
	if task == "CaptureRGBD" || task == "LocateObject" {
		return context.WithValue(ctx, visionStatusRead{}, true)
	}
	return ctx
}

func (s *AbilityDebugService) monitor(ctx context.Context, id string) {
	interval := s.Interval
	if interval <= 0 {
		interval = 200 * time.Millisecond
	}
	defer s.cancelMonitor(id)
	for poll := 0; ; poll++ {
		execution, err := s.Store.GetAbilityDebug(id)
		if err != nil || abilityDebugTerminal(execution.Status) {
			return
		}
		readCtx := ctx
		if poll < 2 {
			readCtx = visionDebugContext(ctx, execution.TaskName)
		}
		stampVision(id, "query")
		var state AbilityExecution
		var pollErr error
		complete, _ := ctx.Value(captureCompletionKey{}).(*captureCompletion)
		if poll == 0 && complete != nil && complete.valid && ctx.Err() == nil && execution.Status == "running" &&
			execution.TaskName == "CaptureRGBD" && execution.InvocationID == id && id == complete.id &&
			execution.AbilityInstanceID == complete.instance && execution.FrameworkTaskID == complete.frameworkID {
			stampVision(id, "framework_completion_used")
			state = complete.state
		} else {
			state, pollErr = s.Client.GetExecution(readCtx, execution.AbilityInstanceID, execution.InvocationID, 0)
		}
		stampVision(id, "query_return")
		if pollErr != nil {
			if ctx.Err() != nil {
				return
			}
			execution.Status = "interrupted"
			execution.Error = map[string]any{"code": "ABILITY_UNAVAILABLE", "message": pollErr.Error()}
		} else {
			// StopExecution 可能与本次查询并发。重新读取状态，避免迟到的
			// running 响应覆盖已经持久化的 stopping/stopped。
			latest, latestErr := s.Store.GetAbilityDebug(id)
			if latestErr != nil || latest.Status == "stopping" || abilityDebugTerminal(latest.Status) {
				return
			}
			execution = latest
			execution = applyDebugState(execution, state)
		}
		execution.Revision++
		execution.UpdatedAt = time.Now().UTC()
		stampVision(id, "before_terminal_save")
		saveErr := s.Store.SaveAbilityDebug(execution)
		stampVision(id, "after_terminal_save")
		if saveErr == nil && abilityDebugTerminal(execution.Status) {
			finishVision(id)
		}
		s.report(execution)
		if abilityDebugTerminal(execution.Status) {
			return
		}
		wait := interval
		if readCtx.Value(visionStatusRead{}) == true && wait > 25*time.Millisecond {
			wait = 25 * time.Millisecond
		}
		timer := time.NewTimer(wait)
		select {
		case <-ctx.Done():
			timer.Stop()
			return
		case <-timer.C:
		}
	}
}

func (s *AbilityDebugService) cancelMonitor(id string) {
	s.mu.Lock()
	cancel := s.active[id]
	delete(s.active, id)
	s.mu.Unlock()
	if cancel != nil {
		cancel()
	}
}

func (s *AbilityDebugService) busyLocked() bool {
	items, err := s.Store.ListActiveAbilityDebug()
	return err != nil || len(items) > 0
}

func (s *AbilityDebugService) report(execution AbilityDebugExecution) {
	if s.Events != nil {
		s.Events(cloneAbilityDebug(execution))
	}
}

func applyDebugState(execution AbilityDebugExecution, state AbilityExecution) AbilityDebugExecution {
	execution.Status = string(normalizeActionStatus(state.Status))
	execution.Feedback = append([]AbilityFeedback(nil), state.Feedback...)
	execution.Observations = cloneMaps(state.Observations)
	execution.Result = cloneMap(state.Result)
	execution.Error = cloneMap(state.Error)
	return execution
}

func abilityDebugTerminal(status string) bool {
	switch status {
	case "succeeded", "failed", "stopped", "interrupted":
		return true
	default:
		return false
	}
}

func cloneAbilityDebug(source AbilityDebugExecution) AbilityDebugExecution {
	result := source
	result.Input = cloneMap(source.Input)
	result.Feedback = append([]AbilityFeedback(nil), source.Feedback...)
	result.Observations = cloneMaps(source.Observations)
	result.Result = cloneMap(source.Result)
	result.Error = cloneMap(source.Error)
	return result
}

// This short-lived result is private to one StartTask. Consume only the
// framework's completed, identity-matched, read-only RGBD record.
type captureCompletionKey struct{}
type captureCompletion struct {
	id          string
	instance    string
	frameworkID string
	state       AbilityExecution
	valid       bool
}

func (a *captureCompletion) accept(ctx context.Context, instance, task, taskID string, input, payload map[string]any) {
	if a == nil || ctx.Err() != nil || task != "CaptureRGBD" || instance != a.instance || taskID == "" ||
		a.id == "" || input["invocation_id"] != a.id {
		return
	}
	record := payload
	if nested, ok := payload["execution"].(map[string]any); ok {
		record = nested
	}
	if record["invocation_id"] != a.id || record["task_name"] != "CaptureRGBD" || record["status"] != "succeeded" {
		return
	}
	state, err := decodeAbilityExecution(payload)
	if err != nil || state.Status != "succeeded" || len(state.Error) != 0 {
		return
	}
	items, ok := state.Result["artifact_candidates"].([]any)
	if !ok || len(items) != 2 {
		return
	}
	seen := map[string]bool{}
	for _, v := range items {
		frame, ok := v.(map[string]any)
		if !ok {
			return
		}
		sensor, ok := frame["sensor_id"].(string)
		if !ok || seen[sensor] || (sensor != "camera.depth" && sensor != "camera.rgb") {
			return
		}
		id, ok := frame["candidate_id"].(string)
		if !ok || id == "" || frame["sequence"] == nil || frame["generation"] == nil {
			return
		}
		seen[sensor] = true
	}
	a.frameworkID = taskID
	a.state = state
	a.valid = true
}
