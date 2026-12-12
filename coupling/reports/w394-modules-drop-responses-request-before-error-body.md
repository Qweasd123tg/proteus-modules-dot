# W394 · Responses: освободить отправленный запрос до чтения ошибки

Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`; Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`; исходный Dot `5ebded9f9b9c62cf4dd062ea3b7397b2d5bda1d8`. SHA-256 патча: `b0fae636a521985255ed02e286a69acf8bfd3c11dd5e1565f46a1c10aafd8966`.

При отправке в `model/model-pack/src/adapters/openai/transport.rs` исходный JSON уже освобождался после сериализации. Однако шаблон HTTP-запроса со всеми байтами нужен при повторе запроса, а затем при однократном обновлении доступа после 401. Даже после последней попытки он оставался в памяти до окончания `ensure_success(response).await`. При медленном отказе сервер мог надолго задержать чтение даже небольшого тела ошибки.

Единственное изменение поведения памяти: после обеих возможных фаз и **до** чтения ошибки явно освободить собственную ссылку на шаблон с помощью `drop(request)`. Байты, заголовки, авторизация, повторы, момент получения ответа и предел тела ошибки (16 КиБ) не меняются. Если фактическая отправка ещё идёт, транспорт может удерживать собственную ссылку. При успешном ответе чтения ошибки нет. Это не ускорение обычного запроса и не снижение общего пика.

## Что показала проверка ёмкости

По исходникам закреплённых зависимостей: reqwest 0.12.28 вызывает serde_json::to_vec (1.0.151), затем bytes 1.11.1 сохраняет исходную ёмкость Vec в общем буфере. Повторы делят одни и те же байты, а не копируют тело целиком.

Четыре запроса по 4 МиБ: у отдельной лабораторной версии с `serde_json::to_vec` и `shrink_to_fit` перед передачей байтов в reqwest уменьшение живых выделений во время ожидания заголовков составило 16.00 МиБ по медиане пар. Изменение анонимной PSS в тот же момент (исходная минус опытная): +4.00 МиБ. Ёмкость Vec не равна физическим страницам. Уменьшение ёмкости сократило пик живых выделений с 37 877 485 до 25 294 571 Б, но увеличило сумму размеров запросов к аллокатору с 50,5 до 67,3 МБ к моменту ожидания заголовков. Это не счётчик скопированных байтов. Время четырёх передач нестабильно; нельзя приписывать выигрыш или проигрыш этому изменению. **В патче нет shrink:** единственная проверенная форма большого тела не оправдывает замену стандартного сериализатора при каждом запросе. Ручная версия на корректном JSON совпала по сети, но идёт через serde_json::to_vec до проверки ошибки построителя и может потребовать перераспределения или копирования. Для продолжения отдельно проверить крупное изображение, много мелких полей, повторные ходы в одном процессе, малые тексты и разные аллокаторы.

Вместо уменьшения ёмкости выбран ранний `drop`: при задержке **тела финального отказа** экономия 32.00 МиБ живых выделений, 12.01 МиБ анонимной PSS по медиане шести пар. До получения заголовков он ничего высвобождать не должен. Снижение пика сериализации или памяти готового приложения не заявляется.

## Проверки

- Прямое и обратное применение `git apply --whitespace=error-all` на чистой версии и с #1707, #1723, #1897, #1903, #1909 в обоих порядках; деревья model-pack совпали. Также исходник совпадает с Modules `4c8e784486d9c20924aabda298b792a90c42730a`, там дополнительно проверена совместимость с #1660. Rustfmt 1.95.0 и 1.100.1.
- Метаданные полного model-pack rustc 1.95.0 с пересобранными четырьмя локальными библиотеками Core на закреплённой ревизии, кэшированные внешние зависимости по Cargo.lock. Выборочные нативные тесты адаптера: чистая версия 51/51, составная 53/53. Измерительный тест запущен отдельно. Не полный cargo test. В двух тестах retry использовано реальное время вместо паузы виртуального таймера. Проверены в том числе 401 с обновлением и сохранением заголовков, отказ без повторной отправки, лимит повторов, неклонируемый поток, ошибка построителя до сети, ошибки сериализации, одинарное кодирование повторов и SSE.
- В лабораторном бинарнике для каждой версии сопоставлены три варианта: неизменённый метод, только сокращение ёмкости и только раннее освобождение. Для каждого проверены 200, 400, 401 без обновления, 429, 500→200, 503→500. Проверены точные тела POST с Unicode и экранированием, адрес, Content-Type, авторизация-заглушка, дополнительный заголовок, Accept при стриминге, число отправок и идентичность конечного результата/типизированной ошибки. Только loopback-сервер и синтетические данные, без реальных провайдеров.

## Методика замера

18 отдельных процессов по 4 одновременных POST в локальный TCP-сервер того же процесса, без proxy. Тело каждого запроса содержит поле input из 4 × 1024 × 1024 символов x, поле stream чередуется между true и false. Сервер по частям сверяет все байты и заголовки. После приёма всех четырёх тел ждёт 15 мс до заголовков ответа, затем 25 мс до тела 400 с кодом context_length_exceeded. Проверяются все 72 результата. Первый замер после создания исходных тел. Снимки /proc/self/smaps_rollup, живые байты и максимум живых байтов по GlobalAlloc (обёртка над System; realloc учитывает новый размер вместо старого). Значения в таблицах абсолютные, медианы по каждому варианту. Время включает проверку локальным сервером и не является продуктовым бенчмарком. Сборка теста неоптимизированная.

### Чистая версия, две тройки

| Вариант | Фаза | Живые байты | Макс. живых байтов к фазе | PSS, КиБ | Pss_Anon, КиБ |
|---|---|---:|---:|---:|---:|
| База | До передачи | 16864061 | 16864061 | 26398 | 21220 |
| shrink | До передачи | 16864064 | 16864064 | 26398 | 21220 |
| drop | До передачи | 16864061 | 16864061 | 26552 | 21218 |
| База | Ждём заголовки | 33791871 | 37877485 | 27128 | 21468 |
| shrink | Ждём заголовки | 17014684 | 25294571 | 23004 | 17376 |
| drop | Ждём заголовки | 33791839 | 37877485 | 27282 | 21466 |
| База | Ждём тело отказа | 33799047 | 37877485 | 27204 | 21480 |
| shrink | Ждём тело отказа | 17021860 | 25294571 | 23080 | 17388 |
| drop | Ждём тело отказа | 241413 | 37877485 | 15058 | 9178 |
| База | После возврата | 76597 | 37877485 | 14996 | 9208 |
| shrink | После возврата | 76600 | 25294571 | 10868 | 5112 |
| drop | После возврата | 76565 | 37877485 | 15086 | 9206 |

* shrink / headers: экономия Pss_Anon в парах, КиБ: 4092, 4092.
* shrink / body: экономия Pss_Anon в парах, КиБ: 4092, 4092.
* new / headers: экономия Pss_Anon в парах, КиБ: 4, 0.
* new / body: экономия Pss_Anon в парах, КиБ: 12304, 12300.
* old: до приёма четырёх тел, мс: 757.47, 457.81.
* shrink: до приёма четырёх тел, мс: 473.09, 548.85.
* new: до приёма четырёх тел, мс: 473.38, 449.57.

### С #1909 и предшествующими, четыре тройки

| Вариант | Фаза | Живые байты | Макс. живых байтов к фазе | PSS, КиБ | Pss_Anon, КиБ |
|---|---|---:|---:|---:|---:|
| База | До передачи | 16864061 | 16864061 | 26855 | 21222 |
| shrink | До передачи | 16864064 | 16864064 | 26837 | 21220 |
| drop | До передачи | 16864061 | 16864061 | 26715 | 21222 |
| База | Ждём заголовки | 33791871 | 37877485 | 27425 | 21470 |
| shrink | Ждём заголовки | 17014652 | 25294571 | 23315 | 17376 |
| drop | Ждём заголовки | 33791871 | 37877485 | 27437 | 21470 |
| База | Ждём тело отказа | 33799047 | 37877485 | 27565 | 21482 |
| shrink | Ждём тело отказа | 17021828 | 25294571 | 23455 | 17388 |
| drop | Ждём тело отказа | 241445 | 37877485 | 15253 | 9182 |
| База | После возврата | 76597 | 37877485 | 15317 | 9210 |
| shrink | После возврата | 76568 | 25294571 | 11215 | 5112 |
| drop | После возврата | 76597 | 37877485 | 15313 | 9210 |

* shrink / headers: экономия Pss_Anon в парах, КиБ: 4092, 4092, 4096, 4092.
* shrink / body: экономия Pss_Anon в парах, КиБ: 4092, 4092, 4096, 4092.
* new / headers: экономия Pss_Anon в парах, КиБ: -4, 0, 0, 0.
* new / body: экономия Pss_Anon в парах, КиБ: 12296, 12300, 12300, 12300.
* old: до приёма четырёх тел, мс: 534.5, 471.55, 510.37, 454.65.
* shrink: до приёма четырёх тел, мс: 497.59, 465.04, 477.7, 461.06.
* new: до приёма четырёх тел, мс: 477.84, 442.11, 463.65, 516.62.

В таблице «База» соответствует old, «drop» соответствует new. Первая пара троек old / shrink / new и new / shrink / old, затем для стека ещё shrink / old / new и new / old / shrink. Память тестового процесса не равна памяти всего Proteus.

## Как воспроизвести замер старого и нового методов

В отдельной рабочей копии сохранить рядом с новым методом прежний `send_response` под именем `send_response_before`. Для третьего варианта копировать **прежний** метод под именем `send_response_compact`, в нём вместо `.json(&body)` закончить builder после `.header(CONTENT_TYPE, "application/json")` и до проверки stream выполнить:

```rust
request = if let Ok(mut bytes) = serde_json::to_vec(&body) {
    bytes.shrink_to_fit();
    request.body(bytes)
} else {
    request.json(&body)
};
```

Это только стенд, не дополнительная производственная правка. Ниже приведён сам измерительный тест. Для локального повтора в model-pack временно подключить `#[cfg(test)] mod alloc;` в src/lib.rs и `#[cfg(test)] mod w394;` в src/adapters/openai.rs. Если в тестовой сборке уже есть глобальный аллокатор, использовать отдельную конфигурацию тестов, не подключать два аллокатора одновременно. В Linux запускать каждый вариант в новом процессе, например `TRIAL=old cargo test -p model-pack --lib w394::delayed -- --ignored --nocapture --test-threads=1` и аналогично для shrink и new. Исходные измерения получены отдельной выборочной rustc-сборкой, поэтому абсолютные цифры через Cargo могут отличаться. Строки SNAP: вариант, фаза, живые байты, пик живых байтов, PSS и Pss_Anon в КиБ, длительность в мкс, накопленный запрошенный размер и количество alloc/realloc.

<details>
<summary>Измерительный тест и счётчик для отдельной копии</summary>

`src/alloc.rs`

```rust
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicBool, AtomicIsize, Ordering::SeqCst};
pub(crate) static LIVE: AtomicIsize = AtomicIsize::new(0);
pub(crate) static PEAK: AtomicIsize = AtomicIsize::new(0);
pub(crate) static TURN: AtomicBool = AtomicBool::new(false);
fn bump(n: isize) {
    let live = LIVE.fetch_add(n, SeqCst) + n;
    if TURN.load(SeqCst) {
        PEAK.fetch_max(live, SeqCst);
    }
}
struct Counter;
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let p = unsafe { System.alloc(l) };
        if !p.is_null() {
            requested(l.size());
            bump(l.size() as isize);
        }
        p
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        bump(-(l.size() as isize));
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        let q = unsafe { System.realloc(p, l, n) };
        if !q.is_null() {
            requested(n);
            bump(n as isize - l.size() as isize);
        }
        q
    }
}
#[global_allocator]
static ALLOC: Counter = Counter;
use std::sync::atomic::AtomicUsize;
pub(crate) static REQ: AtomicIsize = AtomicIsize::new(0);
pub(crate) static COUNT: AtomicUsize = AtomicUsize::new(0);
pub(crate) fn requested(n: usize) {
    if TURN.load(SeqCst) {
        REQ.fetch_add(n as isize, SeqCst);
        COUNT.fetch_add(1, SeqCst);
    }
}

```

`src/adapters/openai/w394.rs`

```rust
use super::*;
use crate::alloc::{COUNT, LIVE, PEAK, REQ, TURN};
use reqwest::header::HeaderMap;
use std::{
    fs,
    sync::atomic::Ordering::SeqCst,
    time::{Duration, Instant},
};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::TcpListener,
};
fn snapshot(phase: &str, mode: &str, us: u128) {
    let live = LIVE.load(SeqCst);
    let peak = PEAK.load(SeqCst);
    let s = fs::read_to_string("/proc/self/smaps_rollup").unwrap();
    let v = |k: &str| {
        s.lines()
            .find(|r| r.starts_with(k))
            .unwrap()
            .split_whitespace()
            .nth(1)
            .unwrap()
            .parse::<usize>()
            .unwrap()
    };
    println!(
        "SNAP {mode} {phase} {live} {peak} {} {} {us} {} {}",
        v("Pss:"),
        v("Pss_Anon:"),
        REQ.load(SeqCst),
        COUNT.load(SeqCst)
    );
}
#[tokio::test]
#[ignore]
async fn delayed() {
    let Ok(mode) = std::env::var("TRIAL") else {
        return;
    };
    let mode = mode.as_str();
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{}", listener.local_addr().unwrap());
    let mut client = OpenAiResponsesClient::from_provider_config(
        json!({"api_key":"fixture-api-key","base_url":url,"request_max_retries":1}),
    )
    .unwrap();
    client.http = reqwest::Client::builder().no_proxy().build().unwrap();
    const N: usize = 4 * 1024 * 1024;
    let bodies: Vec<_> = (0..4)
        .map(|i| json!({"input":"x".repeat(N),"stream":i%2==0}))
        .collect();
    let mut headers = HeaderMap::new();
    headers.insert("x-fixture", "unchanged".parse().unwrap());
    let clients = futures_util::future::join_all(bodies.into_iter().map(|body| {
        let client = &client;
        let headers = &headers;
        async move {
            let result = match mode {
                "old" => client.send_response_before(body, headers).await,
                "new" => client.send_response(body, headers).await,
                "shrink" => client.send_response_compact(body, headers).await,
                _ => unreachable!(),
            };
            let err = result.unwrap_err();
            let failure = err.downcast_ref::<ModelFailure>().unwrap();
            assert!(matches!(
                failure.kind,
                ModelFailureKind::ContextWindowExceeded
            ));
            assert_eq!(failure.message, "fixture");
        }
    }));
    PEAK.store(LIVE.load(SeqCst), SeqCst);
    TURN.store(true, SeqCst);
    snapshot("base", mode, 0);
    let start = Instant::now();
    let server = async {
        let mut sockets = Vec::new();
        let mut streams = 0;
        for _ in 0..4 {
            let (mut sock, _) = listener.accept().await.unwrap();
            let mut h = Vec::new();
            while !h.ends_with(b"\r\n\r\n") {
                h.push(sock.read_u8().await.unwrap());
                assert!(h.len() < 4096);
            }
            let h = String::from_utf8(h).unwrap().to_ascii_lowercase();
            assert!(h.starts_with("post /responses http/1.1\r\n"));
            for key in [
                "content-type: application/json",
                "x-fixture: unchanged",
                "authorization: bearer fixture-api-key",
            ] {
                assert_eq!(h.lines().filter(|l| *l == key).count(), 1);
            }
            let stream = h.contains("accept: text/event-stream");
            streams += stream as i32;
            let prefix = br#"{"input":""#;
            let tail = format!("\",\"stream\":{stream}}}");
            assert!(h.contains(&format!(
                "content-length: {}\r\n",
                prefix.len() + N + tail.len()
            )));
            let mut data = [0u8; 16384];
            sock.read_exact(&mut data[..prefix.len()]).await.unwrap();
            assert_eq!(&data[..prefix.len()], prefix);
            for _ in 0..N / data.len() {
                sock.read_exact(&mut data).await.unwrap();
                assert!(data.iter().all(|&x| x == b'x'));
            }
            sock.read_exact(&mut data[..tail.len()]).await.unwrap();
            assert_eq!(&data[..tail.len()], tail.as_bytes());
            sockets.push(sock);
        }
        assert_eq!(streams, 2);
        let elapsed = start.elapsed().as_micros();
        tokio::time::sleep(Duration::from_millis(15)).await;
        snapshot("headers", mode, elapsed);
        let msg = br#"{"error":{"code":"context_length_exceeded","message":"fixture"}}"#;
        for sock in &mut sockets {
            sock.write_all(
                format!(
                    "HTTP/1.1 400 Bad Request\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                    msg.len()
                )
                .as_bytes(),
            )
            .await
            .unwrap();
        }
        tokio::time::sleep(Duration::from_millis(25)).await;
        snapshot("body", mode, elapsed);
        for sock in &mut sockets {
            sock.write_all(msg).await.unwrap();
        }
    };
    tokio::time::timeout(Duration::from_secs(5), async {
        tokio::join!(server, clients);
    })
    .await
    .unwrap();
    snapshot("done", mode, 0);
    TURN.store(false, SeqCst);
}

```

</details>
