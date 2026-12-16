package pilot
import ("context";"testing")
func TestRGBDCompletionBinding(t *testing.T){
 for _, variant := range []string{"valid","nested","cancelled","different-id","wrong-task","not-done","no-framework-id","wrong-instance","no-depth","wrong-input","failed","partial"}{
  t.Run(variant,func(t *testing.T){
   ctx,cancel:=context.WithCancel(context.Background());defer cancel()
   rgb:=map[string]any{"sensor_id":"camera.rgb","candidate_id":"rgb","sequence":3,"generation":2}
   dep:=map[string]any{"sensor_id":"camera.depth","candidate_id":"depth","sequence":7,"generation":2}
   input:=map[string]any{"invocation_id":"a"}
   body:=map[string]any{"invocation_id":"a","task_name":"CaptureRGBD","status":"succeeded","result":map[string]any{"artifact_candidates":[]any{rgb,dep}}}
   instance,id:="sensor","f"
   switch variant{
   case "nested":body=map[string]any{"execution":body}
   case "cancelled":cancel()
   case "different-id":body["invocation_id"]="b"
   case "wrong-task":body["task_name"]="LocateObject"
   case "not-done":body["status"]="running"
   case "no-framework-id":id=""
   case "wrong-instance":instance="other"
   case "no-depth":dep["sensor_id"]="camera.rgb"
   case "wrong-input":input["invocation_id"]="b"
   case "failed":body["error"]=map[string]any{"code":"bad"}
   case "partial":delete(dep,"sequence")
   }
   c:=captureCompletion{id:"a",instance:"sensor"}
   c.accept(ctx,instance,"CaptureRGBD",id,input,body)
   if c.valid!=(variant=="valid"||variant=="nested"){t.Errorf("valid=%t",c.valid)}
  })
 }
}
