package main
import("context";"net/http";"net/http/httptest";"testing";"sync/atomic")
func TestPoll(t *testing.T){
 var count atomic.Int32
 server:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  count.Add(1)
  if r.URL.Path=="/api/worker/lease"{w.Write([]byte(`{"case_id":"abc","token":"xyz","attempt":1}`));return}
  if r.URL.Path=="/api/worker/execute"{w.Write([]byte(`{"result":"done"}`));return}
  http.Error(w,"bad",404)
 }))
 defer server.Close()
 if err:=poll(context.Background(),server.Client(),server.URL);err!=nil{t.Fatal(err)}
 if count.Load()!=2{t.Fatalf("expected two requests, got %d",count.Load())}
}
