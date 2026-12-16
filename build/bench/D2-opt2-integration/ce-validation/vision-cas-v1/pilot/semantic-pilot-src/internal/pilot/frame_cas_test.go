package pilot

import (
	"database/sql"
	_ "modernc.org/sqlite"
	"path/filepath"
	"testing"
)

func TestFrameCAS(t *testing.T) {
	for _, test := range []string{"success", "stopping", "stopped", "wrong-instance", "wrong-task", "wrong-invocation", "revision", "closed"} {
		t.Run(test, func(t *testing.T) {
			path := filepath.Join(t.TempDir(), "db")
			db, err := sql.Open("sqlite", path)
			if err != nil {
				t.Fatal(err)
			}
			defer db.Close()
			db.SetMaxOpenConns(1)
			_, err = db.Exec("PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; CREATE TABLE pilot_ability_debug(id TEXT PRIMARY KEY,status TEXT NOT NULL,body BLOB NOT NULL)")
			if err != nil {
				t.Fatal(err)
			}
			st := &SQLiteStore{db: db}
			a := AbilityDebugExecution{ID: "test-a", InvocationID: "test-a", AbilityInstanceID: "cap", RobotID: "r", TaskName: "CaptureRGBD", Status: "starting", Revision: 1}
			if err = st.SaveAbilityDebug(a); err != nil {
				t.Fatal(err)
			}
			b := a
			b.Status = "succeeded"
			b.Revision = 2
			b.FrameworkTaskID = "tid-5"
			prior := a
			switch test {
			case "stopping", "stopped":
				prior.Status = test
				prior.Revision++
			case "revision":
				prior.Revision++
			case "wrong-instance":
				b.AbilityInstanceID = "bad"
			case "wrong-task":
				b.TaskName = "LocateObject"
			case "wrong-invocation":
				b.InvocationID = "different"
			}
			if err = st.SaveAbilityDebug(prior); err != nil {
				t.Fatal(err)
			}
			if test == "closed" {
				db.Close()
			}
			ok, err := st.commitCapturedFrame(a, b)
			if ok != (test == "success") || (ok && err != nil) {
				t.Fatalf("CAS outcome %v %v", ok, err)
			}
			if test == "closed" && err == nil {
				t.Fatal("lost error")
			}
			if ok {
				prior = b
				if again, _ := st.commitCapturedFrame(a, b); again {
					t.Fatal("double commit")
				}
			}
			db.Close()
			reopened, err := sql.Open("sqlite", path)
			if err != nil {
				t.Fatal(err)
			}
			defer reopened.Close()
			actual, err := (&SQLiteStore{db: reopened}).GetAbilityDebug(a.ID)
			if err != nil || actual.Status != prior.Status || actual.Revision != prior.Revision || actual.FrameworkTaskID != prior.FrameworkTaskID {
				t.Fatalf("readback %s %v", actual.Status, err)
			}
		})
	}
}
