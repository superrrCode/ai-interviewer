// Concurrent HTTP worker for the local RelayProof execution API.
package main

import (
 "bytes"
 "context"
 "encoding/json"
 "errors"
 "flag"
 "fmt"
 "io"
 "log"
 "net/http"
 "os"
 "os/signal"
 "sync"
 "time"
)

type Lease struct {
 CaseID string `json:"case_id"`
 Token string `json:"token"`
 Attempt int `json:"attempt"`
}

func post(ctx context.Context, client *http.Client, url string, input any, output any) error {
 var body []byte
 if input != nil { var err error; body,err=json.Marshal(input); if err!=nil{return err} }
 req,err:=http.NewRequestWithContext(ctx,http.MethodPost,url,bytes.NewReader(body))
 if err!=nil{return err}
 req.Header.Set("Content-Type","application/json")
 res,err:=client.Do(req);if err!=nil{return err};defer res.Body.Close()
 if res.StatusCode>=300 {return fmt.Errorf("HTTP %d",res.StatusCode)}
 return json.NewDecoder(io.LimitReader(res.Body,1<<20)).Decode(output)
}

func poll(ctx context.Context, client *http.Client, base string) error {
 var task *Lease
 if err:=post(ctx,client,base+"/api/worker/lease",nil,&task);err!=nil{return err}
 if task==nil{return nil}
 var result map[string]string
 if err:=post(ctx,client,base+"/api/worker/execute",task,&result);err!=nil{return err}
 log.Printf("case=%s attempt=%d result=%s",task.CaseID,task.Attempt,result["result"])
 return nil
}

func main(){
 base:=flag.String("url","http://127.0.0.1:8000","local API origin")
 n:=flag.Int("workers",4,"parallel pollers (1-32)")
 flag.Parse()
 if *n<1 || *n>32{log.Fatal("workers must be 1-32")}
 ctx,stop:=signal.NotifyContext(context.Background(),os.Interrupt);defer stop()
 client:=&http.Client{Timeout:5*time.Second}
 var wg sync.WaitGroup
 for i:=0;i<*n;i++ {wg.Add(1);go func(){
   defer wg.Done()
   t:=time.NewTicker(250*time.Millisecond);defer t.Stop()
   for {select{
    case <-ctx.Done():return
    case <-t.C:
      if err:=poll(ctx,client,*base);err!=nil&&!errors.Is(err,context.Canceled){log.Print(err)}
   }}
 }()}
 wg.Wait()
}
