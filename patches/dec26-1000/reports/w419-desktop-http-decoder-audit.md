# W419 — Desktop HTTP/SSE: границы семантики быстрого декодирования и проверка буфера каталога

Статус: **только находки, без продуктового патча и без зачёта в номерную серию**. Desktop main `e4275495dc9f4ed2153f9e7c5ecfb0469cb1031e`, `src/api/mod.rs` blob `307f6fdbd3436c7caf7db60977369d21c5cec01c`; AGENTS.md прочитан. Закреплённый Core contracts `d897559b8649eb3a775c55ee1622443a9131371e`; serde_json 1.0.152 с preserve_order/raw_value/float_roundtrip, без arbitrary_precision/unbounded_depth. Обе проверки выполнены на реальных закреплённых Rust-библиотеках из локального build, без изменения рабочих веток, пинов и сетевого API.

## 1. Прямой SSE-декодер и несовместимое повреждённое неизвестное поле

Upstream `parse_output` пытается напрямую разобрать типизированный `RuntimeEvent` или `SnapshotEvent`, когда оба тега идут первыми (обычный формат Core). В других случаях используется канонический `serde_json::from_str::<StdioOutput>`. Быстрый путь старается устранять промежуточный Content при внутренних тегах.

В W418 попытка использовать такую же схему в ResumeUpdate была отклонена: точно воспроизведено различие при неизвестном вложенном поле с числом вне диапазона и слишком большой глубиной. W419 подтвердил **существующую** аналогичную разницу в текущем `parse_output` для обоих типов SSE.

| Вложенное неизвестное поле | Канонический StdioOutput | Действующий parse_output |
|---|---|---|
| конечное число 123 | принимает | принимает |
| 1e99999999999999999 | number out of range | принимает, игнорирует поле |
| 200 вложенных массивов | recursion limit exceeded | принимает, игнорирует поле |
| синтаксически недопустимый токен [x] | отклоняет | отклоняет |

Причина: внутренне тегированная десериализация буферизует Content и действительно интерпретирует каждое значение. Direct typed путь для unknown полей может вызвать `deserialize_ignored_any`, в serde_json это iterative `ignore_value` / `ignore_exponent` без того же вычисления числа/лимита рекурсии. `deny_unknown_fields` на внешнем snapshot/envelope и обёртках не запрещает неизвестные поля в AppTranscriptMessage или payload Event::AssistantReasoningDelta.

Это конкретная **несовместимость обработки повреждённого неизвестного поля**, не доказанная уязвимость, выполнение кода, утечка или ошибка обычного Core. Текущий типизированный producer Core не генерирует эти поля с такими значениями. Валидные известные данные в fixture одинаковы. Проверка была source-extracted native (реальная функция `parse_output` без изменений, реальные rlibs contracts и serde_json), не полный Desktop/HTTP UI прогон. Existing test `sse_fast_envelope_does_not_relax_or_replace_the_canonical_decoder` проверяет внешние расположения/дубли и malformed payload, но не эти вложенные случаи.

Рекомендация перед дальнейшей оптимизацией: сохранить exact error semantics на границе. Не расширять direct tagged fast-path в другие места по одному префиксу. Возможные варианты — вернуть канонический парсер для соответствующей ветки, либо валидировать без промежуточного дерева неизвестные вложенные значения теми же numeric/depth/string правилами. Второй вариант требует полной проверки и A/B; первый может вернуть прежний расход CPU и ОЗУ. В этом цикле не меняем код и не заявляем, что найденный баг исправлен.

## 2. /sessions — перенос existing read_history_body НЕ принят
Гипотеза: тот же helper, который применяется к успешным /history/page и /history/cached-tail, мог бы уменьшить grow-rounded raw JSON buffer каталогов. Проверил исходную реализацию helper на pinned ureq 3.4.2 и Vec<AppSessionSummary> из реального contracts, localhost HTTP synthetic fixture, типизированный catalog decode и эквивалентная фильтрация одного скрытого черновика. Не менял Api, HTTP contract, разрешения и исходники продукта. Стенд передаёт fixed Content-Length, application/json. Фаза от готовности изолированного клиента до read+decode, удержание до явного drop raw body в fixture (в продукте raw body освобождается после decode), Pss_Anon delta, примерно каждые 2ms. Python localhost server отдельный процесс, не в PSS клиента. 7 A/A+B больших запусков, 5 поменьше, order randomized. Высокий host CPU noise.

| Размер | raw bytes | capacity до → после | Pss_Anon пик Δ КиБ до → после |
|---|---:|---:|---:|
| 50 000 | 12 600 001 | 16 777 216 → 16 777 216 | 27 688 → 27 616 |
| 5 000 | 1 260 001 | 2 097 152 → 2 097 152 | 2838 → 2856 |
| 20 | small | 8192 → 8192 | 172 → 288 |

50k CPU paired +8.62%, 3/7 wins, явного ускорения нет; 5k CPU paired −12.45%, 3/5; на этой нагрузке helper не уменьшает фактическую capacity. Итог **HOLD, не считать полезным патчем**. Перенос пути не публикуется и не применяется. Сырой хеш, длина, число строк после фильтра совпадают; chunked, другой MIME, truncated HTTP, invalid UTF-8 и malformed JSON дали одинаковый результат/ошибку. Не считать capacity экономией фактических анонимных страниц. Не резервировать размер из неподтверждённого заголовка.

## Артефакты
- probe.rs: SHA256 39cc98f47744f417728482bed6a26d9cb91af9d1eccc3c5193a69bae90d8c982
- probe: SHA256 4c7106aee6981566d0f625012fbc8f1e49ea7a3f51ac0e4e890677f7e01af56a
- results.txt: SHA256 80e1249d5bf4bcd07a86e7c884e1838904eaa8b7096cc6099c5550e86e02d3b1
- fixture.rs: SHA256 b7c34c03881b51949506f19705665fe471709ea1606a3ed2936c558849ecfa9c
- fixture: SHA256 94eced6c03c7d73370c383bb948d5e68e28ac817dae2f940968dc036bee26d27
- run.py: SHA256 1d7b31fce30a51ef6fc3c82112a0c1963c263fec6194fe73286a9aa0f23f21e6
- timings.jsonl: SHA256 ca9e8163436d2a78ff77eac27fc9cd09a633954ddda1a3d382daffa4d466f6fa

## Точный SSE reproducer
```rust
use anyhow::{Result,anyhow};
use serde::Deserialize;
use proteus_contracts::app_protocol::{AppSessionSnapshot,AppServerEvent,StdioOutput};
use proteus_contracts::domain::EventEnvelope;
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct EventOutput<'a, T> {
    #[serde(rename = "type")]
    _kind: &'a str,
    event: T,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SnapshotEvent<'a> {
    #[serde(rename = "type")]
    _kind: &'a str,
    snapshot: Box<AppSessionSnapshot>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RuntimeEvent<'a> {
    #[serde(rename = "type")]
    _kind: &'a str,
    envelope: Box<EventEnvelope>,
}

fn parse_output(data: &str) -> Result<Box<AppServerEvent>> {
    // Core emits both tags first. Decode the typed payload directly: passing
    // through two internally tagged enums stages every nested field twice,
    // even for one text delta. Keep the canonical decoder for other layouts,
    // extra fields and all diagnostics. Never strip bytes from Serde's input.
    if let Some(body) = data
        .trim_ascii_start()
        .strip_prefix(r#"{"type":"event","event":{"type":"#)
    {
        if body.starts_with(r#""runtime","#)
            && let Ok(output) = serde_json::from_str::<EventOutput<'_, RuntimeEvent<'_>>>(data)
        {
            return Ok(Box::new(AppServerEvent::Runtime {
                envelope: output.event.envelope,
            }));
        }
        if body.starts_with(r#""session_snapshot","#)
            && let Ok(output) = serde_json::from_str::<EventOutput<'_, SnapshotEvent<'_>>>(data)
        {
            return Ok(Box::new(AppServerEvent::SessionSnapshot {
                snapshot: output.event.snapshot,
            }));
        }
    }
    match serde_json::from_str::<StdioOutput>(data)? {
        StdioOutput::Event { event } => Ok(event),
        StdioOutput::Response {
            error: Some(error), ..
        } => Err(anyhow!("event stream failed: {error}")),
        StdioOutput::Response { .. } => Err(anyhow!("unexpected response on the event stream")),
    }
}


fn main(){
 let snap=r#"{"type":"event","event":{"type":"session_snapshot","snapshot":{"session_id":"00000000-0000-0000-0000-00000000002a","stream_id":"fixture","seq":1,"transcript":[{"message_id":null,"timestamp_ms":null,"phase":null,"role":"system","text":"ok","images":[],"tool":null,"subagent":null,"streaming":false,"future":VALUE}],"history":null,"execution":{"active":null,"last":null}}}}"#;
 let runtime=r#"{"type":"event","event":{"type":"runtime","envelope":{"schema_version":2,"event_id":"00000000-0000-0000-0000-000000000001","session_id":"00000000-0000-0000-0000-000000000002","thread_id":"00000000-0000-0000-0000-000000000003","turn_id":null,"seq":1,"timestamp_ms":0,"event":{"AssistantReasoningDelta":{"text":"ok","future":VALUE}}}}}"#;
 for (name,template) in [("snapshot",snap),("runtime",runtime)] {
   for (case,value) in [("finite","123".to_owned()),("exponent","1e99999999999999999".to_owned()),("depth",format!("{}0{}","[".repeat(200),"]".repeat(200))),("malformed","[x]".to_owned())] {
     let wire=template.replace("VALUE",&value);
     let old=serde_json::from_str::<StdioOutput>(&wire);let actual=parse_output(&wire);
     println!("{name} {case} canonical_ok={} actual_ok={} canonical_error={:?} actual_error={:?}",old.is_ok(),actual.is_ok(),old.as_ref().err(),actual.as_ref().err());
     if case=="finite" { assert!(old.is_ok() && actual.is_ok(), "invalid fixture: {name}"); }
   }
 }
}

```

## Результат
```text
snapshot finite canonical_ok=true actual_ok=true canonical_error=None actual_error=None
snapshot exponent canonical_ok=false actual_ok=true canonical_error=Some(Error("number out of range", line: 1, column: 318)) actual_error=None
snapshot depth canonical_ok=false actual_ok=true canonical_error=Some(Error("recursion limit exceeded", line: 1, column: 429)) actual_error=None
snapshot malformed canonical_ok=false actual_ok=false canonical_error=Some(Error("expected value", line: 1, column: 308)) actual_error=Some(expected value at line 1 column 308)
runtime finite canonical_ok=true actual_ok=true canonical_error=None actual_error=None
runtime exponent canonical_ok=false actual_ok=true canonical_error=Some(Error("number out of range", line: 1, column: 335)) actual_error=None
runtime depth canonical_ok=false actual_ok=true canonical_error=Some(Error("recursion limit exceeded", line: 1, column: 446)) actual_error=None
runtime malformed canonical_ok=false actual_ok=false canonical_error=Some(Error("expected value", line: 1, column: 325)) actual_error=Some(expected value at line 1 column 325)

```

## HTTP fixture
```rust
use std::{io::{self,Read,Write},fs,collections::HashSet,path::PathBuf,time::Instant}; use proteus_contracts::app_protocol::AppSessionSummary;
fn read_history_body(body: ureq::Body) -> std::result::Result<String, ureq::Error> {
    let planned = body
        .content_length()
        .and_then(|size| usize::try_from(size).ok())
        .filter(|size| (256 * 1024..=16 * 1024 * 1024).contains(size))
        .and_then(|size| {
            let rounded = size.next_power_of_two();
            (rounded - size >= 64 * 1024).then_some((rounded / 2, size))
        });
    let Some((prefix, size)) = planned.filter(|_| body.mime_type() == Some("application/json"))
    else {
        return body.into_with_config().read_to_string();
    };

    let mut reader = body.into_with_config().reader();
    let mut bytes = Vec::new();
    // Leave room for the capped read's EOF check without growing the buffer.
    reader
        .by_ref()
        .take((prefix - 1) as u64)
        .read_to_end(&mut bytes)?;
    let mut next = [0; 2];
    let mut received = 0;
    while received < next.len() {
        match reader.read(&mut next[received..]) {
            Ok(0) => break,
            Ok(count) => received += count,
            Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(error.into()),
        }
    }
    let crossed = received == next.len() && bytes.len() == prefix - 1 && bytes.capacity() == prefix;
    if crossed {
        // Only a received byte beyond the old boundary justifies a reserve.
        // Leave one byte free for read_to_end's final EOF check.
        bytes.reserve_exact(size + 1 - bytes.len());
    }
    bytes.extend_from_slice(&next[..received]);
    if received == next.len() {
        reader.read_to_end(&mut bytes)?;
    }
    String::from_utf8(bytes).map_err(|_| {
        io::Error::new(
            io::ErrorKind::InvalidData,
            "stream did not contain valid UTF-8",
        )
        .into()
    })
}

fn anon()->u64{fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|l|l.starts_with("Pss_Anon:")).unwrap().split_whitespace().nth(1).unwrap().parse().unwrap()}
fn cpu()->u64{fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn main(){
 let args:Vec<_>=std::env::args().collect();
 let mode=&args[1]; let url=&args[2];
 let agent:ureq::Agent=ureq::Agent::config_builder().proxy(None).build().into();
 println!("READY {}",anon());io::stdout().flush().unwrap();let mut tap=String::new();io::stdin().read_line(&mut tap).unwrap();
 let c0=cpu();let clock=Instant::now();
 let result=(|| -> anyhow::Result<(String,Vec<AppSessionSummary>)>{
  let response=agent.get(url).call()?;let status=response.status();let body=response.into_body();
  let body=if mode=="new" && status.is_success(){read_history_body(body)?}else{body.into_with_config().read_to_string()?};
  if !status.is_success(){anyhow::bail!("GET /sessions failed with {status}: {body}");}
  let rows:Vec<AppSessionSummary>=serde_json::from_str(&body)?;
  Ok((body,rows))
 })();
 let cpu_time=cpu()-c0;let wall=clock.elapsed().as_nanos();
 match result {Ok((body,mut rows))=>{
 let held=anon();let len=body.len();let cap=body.capacity();
 let mut h=std::collections::hash_map::DefaultHasher::new();use std::hash::{Hash,Hasher};body.hash(&mut h);
 let hidden:HashSet<PathBuf> = [PathBuf::from("/synthetic/00000000")].into_iter().collect();
 rows.retain(|session|session.message_count>0||!hidden.contains(&session.session_dir));
 println!("DONE {cpu_time} {wall} {held} {len} {cap} {} {} {}",rows.len(),h.finish(),rows.first().map_or(0,|r|r.message_count));std::hint::black_box((body,rows));}
 Err(error)=>{println!("ERR {}",error.to_string());}}
 io::stdout().flush().unwrap();
 std::thread::sleep(std::time::Duration::from_millis(5));
}

```

## Runner
```python
import socket, threading, json, subprocess, random, statistics, time, pathlib, sys
from pathlib import Path
D=Path(__file__).parent
def raw(n):
 return json.dumps([dict(session_dir=f"/synthetic/{i:08}",session_id=f"00000000-0000-0000-0000-{i:012x}",workspace_path="/synthetic/workspace",message_count=i%20,updated_at_ms=1234567890000+i,preview=f"History preview {i:05} "+("日本語 " if i%2 else "chat ")*3,activity=None) for i in range(n)],ensure_ascii=False,separators=(",",":")).encode()
def run(mode,payload,variant="fixed"):
 server=socket.socket();server.bind(("127.0.0.1",0));server.listen(1);url=f"http://127.0.0.1:{server.getsockname()[1]}/sessions?order=created"
 def serve():
  try:
   with server.accept()[0] as s:
    request=b""
    while not request.endswith(b"\r\n\r\n"):
     part=s.recv(4096)
     if not part:return
     request+=part
    assert request.startswith(b"GET /sessions?order=created")
    if variant=="chunked":
     s.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n")
     for pos in range(0,len(payload),16384):
      part=payload[pos:pos+16384];s.sendall(("%x\r\n"%len(part)).encode()+part+b"\r\n")
     s.sendall(b"0\r\n\r\n")
    else:
     mime="text/plain" if variant=="mime" else "application/json"
     n=len(payload)+(777 if variant=="trunc" else 0)
     s.sendall(f"HTTP/1.1 200 OK\r\nContent-Type: {mime}\r\nContent-Length: {n}\r\nConnection: close\r\n\r\n".encode())
     s.sendall(payload)
  except (BrokenPipeError,ConnectionResetError):pass
  finally:server.close()
 thread=threading.Thread(target=serve,daemon=True);thread.start()
 p=subprocess.Popen(["taskset","-c","5",str(D/"fixture"),mode,url],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 ready=p.stdout.readline().split();assert ready[0]=="READY",ready
 base=int(ready[1]);peak=base;p.stdin.write("\n");p.stdin.close()
 while p.poll() is None:
  try:
   for line in Path(f"/proc/{p.pid}/smaps_rollup").read_text().splitlines():
    if line.startswith("Pss_Anon:"):peak=max(peak,int(line.split()[1]));break
  except (FileNotFoundError,ProcessLookupError):pass
  time.sleep(.002)
 out=p.stdout.read().strip();err=p.stderr.read();thread.join(2);assert p.returncode==0,(out,err)
 if out.startswith("ERR"):return [mode,out]
 v=list(map(int,out.split()[1:]));peak=max(peak,v[2]);return [mode,v[0],v[1],peak-base,v[2]-base,*v[3:]]
def main():
 for n in [50000,5000,20]:
  payload=raw(n);rows=[]
  print("SIZE",n,len(payload),flush=True)
  for t in range(7 if n==50000 else 5):
   variants=["old","old","new"];random.Random(t+n).shuffle(variants)
   rr=[run(v,payload) for v in variants];a,b=[x for x in rr if x[0]=="old"];c=next(x for x in rr if x[0]=="new")
   assert a[5]==b[5]==c[5] and a[7:]==b[7:]==c[7:],rr
   rows.append((a,b,c));print(json.dumps([n,t,rr]),flush=True)
  for idx,key in [(1,"cpu"),(2,"wall"),(3,"peak"),(4,"held"),(6,"capacity")]:
   aa=[(a[idx]+b[idx])/2 for a,b,c in rows];new=[c[idx] for a,b,c in rows];rat=[(y/x-1)*100 if x else 0 for x,y in zip(aa,new)]
   print("SUMMARY",n,key,statistics.median(aa),statistics.median(new),statistics.median(rat),sum(r<0 for r in rat),flush=True)
 payload=raw(5000)
 for variant,data in [("chunked",payload),("mime",payload),("trunc",payload),("fixed",b"["+b" "*300000+b"\xff]"),("fixed",payload[:-1]+b"{")]:
  a,b=run("old",data,variant),run("new",data,variant)
  assert (a[1:]==b[1:] if isinstance(a[1],str) else a[5]==b[5] and a[7:]==b[7:]),(variant,a,b)
  print("PARITY",variant,a,b,flush=True)
if __name__=="__main__":main()

```

## Raw measurements
```text
SIZE 50000 12600001
[50000, 0, [["new", 710228873, 792856133, 27616, 27608, 12600001, 16777216, 49999, 4355914063217331316, 1], ["old", 570572012, 790570348, 27680, 27680, 12600001, 16777216, 49999, 4355914063217331316, 1], ["old", 737210811, 1344806028, 27692, 27684, 12600001, 16777216, 49999, 4355914063217331316, 1]]]
[50000, 1, [["new", 315840577, 434491564, 27616, 27608, 12600001, 16777216, 49999, 4355914063217331316, 1], ["old", 828835563, 1295233223, 27688, 27680, 12600001, 16777216, 49999, 4355914063217331316, 1], ["old", 678258374, 851940748, 27688, 27680, 12600001, 16777216, 49999, 4355914063217331316, 1]]]
[50000, 2, [["old", 506645574, 611583719, 27688, 27680, 12600001, 16777216, 49999, 4355914063217331316, 1], ["new", 1071691844, 1673111870, 27616, 27608, 12600001, 16777216, 49999, 4355914063217331316, 1], ["old", 115415931, 263124598, 27692, 27684, 12600001, 16777216, 49999, 4355914063217331316, 1]]]
[50000, 3, [["old", 114682815, 341948586, 27684, 27684, 12600001, 16777216, 49999, 4355914063217331316, 1], ["old", 165467388, 244698092, 27680, 27680, 12600001, 16777216, 49999, 4355914063217331316, 1], ["new", 248968977, 297872989, 27620, 27612, 12600001, 16777216, 49999, 4355914063217331316, 1]]]
[50000, 4, [["old", 859117590, 989727315, 27816, 27808, 12600001, 16777216, 49999, 4355914063217331316, 1], ["new", 199138929, 265061265, 27616, 27608, 12600001, 16777216, 49999, 4355914063217331316, 1], ["old", 276534114, 349495476, 27688, 27680, 12600001, 16777216, 49999, 4355914063217331316, 1]]]
[50000, 5, [["old", 591624770, 772576147, 27692, 27684, 12600001, 16777216, 49999, 4355914063217331316, 1], ["old", 632758892, 1316186666, 27692, 27684, 12600001, 16777216, 49999, 4355914063217331316, 1], ["new", 243668525, 516506250, 27620, 27612, 12600001, 16777216, 49999, 4355914063217331316, 1]]]
[50000, 6, [["old", 228929935, 469194963, 27688, 27680, 12600001, 16777216, 49999, 4355914063217331316, 1], ["old", 265148506, 656426394, 27684, 27684, 12600001, 16777216, 49999, 4355914063217331316, 1], ["new", 288181940, 595510801, 27584, 27576, 12600001, 16777216, 49999, 4355914063217331316, 1]]]
SUMMARY 50000 cpu 567825852.0 288181940 8.615721281728451 3
SUMMARY 50000 wall 669611395.5 516506250 -25.740853751957026 4
SUMMARY 50000 peak 27688.0 27616 -0.26004045073677595 7
SUMMARY 50000 held 27682.0 27608 -0.26732172530886666 7
SUMMARY 50000 capacity 16777216.0 16777216 0.0 0
SIZE 5000 1260001
[5000, 0, [["new", 13478799, 28379102, 2828, 2828, 1260001, 2097152, 4999, 12497331718382542732, 1], ["old", 9063848, 21933838, 2840, 2836, 1260001, 2097152, 4999, 12497331718382542732, 1], ["old", 8310884, 20226463, 2848, 2836, 1260001, 2097152, 4999, 12497331718382542732, 1]]]
[5000, 1, [["old", 6428610, 16363026, 2832, 2832, 1260001, 2097152, 4999, 12497331718382542732, 1], ["old", 6408021, 13290083, 2832, 2832, 1260001, 2097152, 4999, 12497331718382542732, 1], ["new", 4377312, 19935811, 2904, 2892, 1260001, 2097152, 4999, 12497331718382542732, 1]]]
[5000, 2, [["old", 15970679, 35558324, 2840, 2836, 1260001, 2097152, 4999, 12497331718382542732, 1], ["old", 8130054, 18008455, 2832, 2832, 1260001, 2097152, 4999, 12497331718382542732, 1], ["new", 10550032, 29327811, 2836, 2824, 1260001, 2097152, 4999, 12497331718382542732, 1]]]
[5000, 3, [["new", 7437422, 18083936, 2856, 2856, 1260001, 2097152, 4999, 12497331718382542732, 1], ["old", 9342438, 20934596, 2844, 2832, 1260001, 2097152, 4999, 12497331718382542732, 1], ["old", 3822575, 7482930, 2836, 2832, 1260001, 2097152, 4999, 12497331718382542732, 1]]]
[5000, 4, [["old", 6872586, 12547186, 2832, 2832, 1260001, 2097152, 4999, 12497331718382542732, 1], ["new", 4517693, 12621025, 2892, 2888, 1260001, 2097152, 4999, 12497331718382542732, 1], ["old", 7160725, 16717037, 2844, 2832, 1260001, 2097152, 4999, 12497331718382542732, 1]]]
SUMMARY 5000 cpu 7016655.5 7437422 -12.450530031596962 3
SUMMARY 5000 wall 14826554.5 19935811 27.273120116086112 1
SUMMARY 5000 peak 2838.0 2856 0.5633802816901401 1
SUMMARY 5000 held 2832.0 2856 0.8474576271186418 2
SUMMARY 5000 capacity 2097152.0 2097152 0.0 0
SIZE 20 5041
[20, 0, [["old", 420846, 1274858, 292, 44, 5041, 8192, 19, 5766547508342079171, 1], ["old", 827535, 1953534, 48, 40, 5041, 8192, 19, 5766547508342079171, 1], ["new", 4235516, 10365988, 300, 44, 5041, 8192, 19, 5766547508342079171, 1]]]
[20, 1, [["new", 888399, 2376223, 288, 40, 5041, 8192, 19, 5766547508342079171, 1], ["old", 2487234, 10426407, 288, 40, 5041, 8192, 19, 5766547508342079171, 1], ["old", 1097548, 3833742, 288, 40, 5041, 8192, 19, 5766547508342079171, 1]]]
[20, 2, [["old", 1025313, 1437670, 52, 44, 5041, 8192, 19, 5766547508342079171, 1], ["new", 1521861, 1668713, 52, 44, 5041, 8192, 19, 5766547508342079171, 1], ["old", 1885960, 10230766, 292, 44, 5041, 8192, 19, 5766547508342079171, 1]]]
[20, 3, [["new", 376833, 635857, 48, 40, 5041, 8192, 19, 5766547508342079171, 1], ["old", 4480362, 1607472, 292, 44, 5041, 8192, 19, 5766547508342079171, 1], ["old", 1040983, 2352328, 52, 44, 5041, 8192, 19, 5766547508342079171, 1]]]
[20, 4, [["old", 2150293, 3530656, 292, 44, 5041, 8192, 19, 5766547508342079171, 1], ["old", 688646, 691380, 48, 40, 5041, 8192, 19, 5766547508342079171, 1], ["new", 4571332, 11060462, 292, 44, 5041, 8192, 19, 5766547508342079171, 1]]]
SUMMARY 20 cpu 1455636.5 1521861 4.549521807126977 2
SUMMARY 20 wall 2111018.0 2376223 -66.67323742549955 3
SUMMARY 20 peak 172.0 288 0.0 2
SUMMARY 20 held 42.0 44 0.0 1
SUMMARY 20 capacity 8192.0 8192 0.0 0
PARITY chunked ['old', 15990198, 19236827, 2836, 2836, 1260001, 2097152, 4999, 12497331718382542732, 1] ['new', 7371349, 10053045, 2836, 2836, 1260001, 2097152, 4999, 12497331718382542732, 1]
PARITY mime ['old', 9732135, 10533992, 2840, 2836, 1260001, 2097152, 4999, 12497331718382542732, 1] ['new', 12780213, 13442457, 2832, 2832, 1260001, 2097152, 4999, 12497331718382542732, 1]
PARITY trunc ['old', 'ERR io: Peer disconnected'] ['new', 'ERR io: Peer disconnected']
PARITY fixed ['old', 'ERR io: stream did not contain valid UTF-8'] ['new', 'ERR io: stream did not contain valid UTF-8']
PARITY fixed ['old', 'ERR expected `,` or `]` at line 1 column 1260001'] ['new', 'ERR expected `,` or `]` at line 1 column 1260001']

```
