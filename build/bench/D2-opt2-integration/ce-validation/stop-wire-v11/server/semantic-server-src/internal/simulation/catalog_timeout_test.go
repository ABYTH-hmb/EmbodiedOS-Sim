package simulation

import (
	"testing"
	"time"
)

func TestCatalogSceneStartTimeoutPreservesDefaultAndProfileBudget(t *testing.T) {
	if got := catalogSceneStartTimeout(RuntimeProfile{}); got != 3*time.Minute {
		t.Fatalf("未声明预算的现有 Runtime 默认值改变: %v", got)
	}
	if got := catalogSceneStartTimeout(RuntimeProfile{SceneStartTimeoutSeconds: 900}); got != 15*time.Minute {
		t.Fatalf("未采用 Runtime 声明的场景加载预算: %v", got)
	}
}

func TestObservedRuntimeKeepsConfiguredSceneStartBudget(t *testing.T) {
	const installation = "linux-mujoco"
	registry, err := NewRuntimeRegistry(RuntimeBinding{
		InstallationID: installation,
		Profile: RuntimeProfile{RuntimeProfileID: "mujoco", SceneStartTimeoutSeconds: 600},
		Client: &fakeRuntimeClient{},
	})
	if err != nil {
		t.Fatal(err)
	}
	registry.observe(installation, RuntimeProfile{RuntimeProfileID: "mujoco", Available: true})
	profile := registry.Profiles()[0]
	if got := catalogSceneStartTimeout(profile); got != 10*time.Minute {
		t.Fatalf("got observed scene start budget %v, want 10m", got)
	}
	if !profile.Available || !profile.AvailabilityKnown {
		t.Fatal("runtime availability must still come from the observed profile")
	}
}
