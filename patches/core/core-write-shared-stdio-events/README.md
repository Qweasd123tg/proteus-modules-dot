# B88 Core: keep shared events through the bounded stdio writer

Exact Core 5f47abc619b0086c0a09ab52d82eb2e65f59977a. The ordinary stdio subscription deep-cloned a published event when another Arc owner remained, just to put it in a Box for JSON serialization. Pass the existing immutable event owner through the same bounded output queue and serialize with the same borrowed event envelope already used by SSE. Drop it after serialization and before waiting for stdout, as before. All public StdioOutput and AppServerEvent definitions remain untouched; this is a private item type between the producers and their one writer. Session order, skipped re-emitted startup event, output line format, errors, byte retention, ring and queue capacity stay the same. No cross-session data or serialization cache.

The child process-peer producer still uses its existing, owned StdioOutput/Box branch; only the private sender's item type and the corresponding constructor are adapted. Cancellation, reserve/rotation/detach fencing, output order, worker behavior, and capabilities/permissions unchanged.

`./run.sh` compiles exact old/new bridge code, writer loop, frame serializers (including SSE), and peer reserve/detach functions. Inert subscriptions stand in for the application runtime; the actual Tokio channel, bounded writer and 64-byte duplex transport are exercised. Four native tests pass: six fresh/resumed pairings of full NDJSON bytes, malformed-path serialization error and closed reader error; a one-slot queue blocks the peer, retiring it fences a waiting item; SSE snapshot/shutdown/catalog/error frames identical; shared snapshot pointer and exact wire match. No full Core/Portable, network/HTTP or OS stdout process run.

With a synthetic 512 KiB transcript text and another owner still holding the shared event, measured bridge stage makes 6 requests / 525,453 additional live bytes before -> 0 / 0. This is the copy/materialization before serialization, not final serializer output memory or whole-run RSS. Writer queue item size unchanged at 128 bytes on the native fixture.

`./coapply.sh` strict standalone and both orders independently with #1445, #1458, B32, B36, B86, exact b88start a86a2604 -> 600d9600. Only disposable objects and /tmp evidence, no publication.

Дополнительно: весь исходный тестовый граф Core прошёл Rust metadata typecheck на точной базе с патчем и прогретыми зависимостями. Это не линковка и не полный Core-тест.

Применение: git am 0001-core-write-shared-stdio-events.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: e3623424e6c7984a985c8828bf9780d7ddc86245
Дерево: f0d263af7c12ccfe9f14a07820e3e036dadad2f0
Компонент комплекта: core
