# Desktop · ARCH133: одна сборка видимой строки терминала

Самостоятельный патч к `Proteus-harness/Proteus-desktop@8814d334d39484e34da734d324d1e34ff415cc53`. SHA-256 патча `afe5e7e01bc83bc0d712fb794514315c472afc12a50119efd95d080c1df3d72e`. Из корня Desktop: `git apply --check <патч>`, затем `git apply <патч>`.

Движки Alacritty и Ghostty раньше отдельно решали, когда объединять соседние ячейки и какие конечные пробелы можно отбросить. Теперь эти правила принадлежат общему модулю `crates/terminal/src/screen.rs`: совпадает стиль и соседствуют **столбцы сетки**, а не байтовые позиции. Фон, подчёркивание и зачёркивание сохраняют пробелы. Публичные структуры и выбор движка не меняются. Свой разбор Unicode, невидимых символов, цвета, курсора и прокрутки остаётся у каждого адаптера. Ghostty по-прежнему знает число байт первой графемы, Alacritty добавляет символы прямо в строку без промежуточного буфера.

**Код продукта +49/−62, чистое сокращение 13 строк** в трёх файлах. В патче нет изменений тестов, зависимостей или сборки.

## Проверки

- Отдельный стенд на Rust 1.100.1, `rustc --edition=2024 --test -Dwarnings`, обе исходные функции `snapshot` на синтетических **уже декодированных** сетках, с заменой API внешних VT-движков на тестовые источники. На базе и поверх предыдущих 24 патчей Desktop, до и после изменения, при уровнях оптимизации 0 и 3 прошли 5/5 проверок: три неизменённых теста и два дополнительных стендовых. Штатный тест с VT-парсером не запускался.
- Для каждого варианта проверены 3 186 пар входов, по 108 595 позиций на адаптер. 67 185 фрагментов, две палитры, разрывы, комбинируемые знаки, скрытые и широкие символы, хвостовые пробелы и строки до 1 000 столбцов. Снимки сопоставлены с независимой группировкой. Различия движков не сглаживаются: на 946 входах снимки двух движков одинаковы, на 2 240 различаются. **Каждый движок совпал сам с собой до и после**. Трасса с текстами, стилями, координатами, курсором, прокруткой и ёмкостями совпала побайтно: 2 280 102 байта, SHA-256 `200565134bf64f2c5cc86a0d51e81d4741913603d9ce0ab729d48bf7857f202a`. Обнаружены 17/17 контрольных искажений, три из них только по ёмкостям.
- `git apply --check --whitespace=error-all`, обратное применение, проверка режимов и хешей, `git diff --check`, `rustfmt --check`. Деревья: `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` → `6e48cc43163489bc1f88c09712b4fc4292f62963`. С серией ARCH108–111, 113–132 (адаптация #0544 вместо исходного патча): `bc9d2e67de0bdd2e7d6154eefbdda588adf25fe3` → `59b06eab6f9f7a1bf4087a22e746a24d025b9365`. Оба порядка применения дали одинаковое дерево и полностью обратимы.

Офлайн Cargo не разрешил закреплённую зависимость Core в рабочей области, отдельно не нашёл `alacritty_terminal`. Полной сборки, проверки настоящего VT-парсера, PTY, GPUI и измерений FPS или расхода памяти нет. С установленными зависимостями для проверки самого крейта: `cargo test --locked -p proteus-terminal --lib`, затем с `--features ghostty-vt`.

## Короткая независимая перепроверка без внешних библиотек

После применения патча запустить этот Python 3 из корня Desktop с доступным исходным коммитом и Rust в PATH. Сравнивает непосредственно старые участки кода двух движков и новый общий код. На стенде получено `65536 OK`. Это отдельная проверка сборки и обрезки строк, не повтор всего стенда.

```python
import pathlib, subprocess as sp, tempfile
root=pathlib.Path("crates/terminal/src")
def original(f):
    return sp.check_output(["git","show","8814d334d39484e34da734d324d1e34ff415cc53:"+str(root/f)],text=True)
def part(s,i,j):
    return s[s.index(i):s.index(j,s.index(i))]
a,g=original("alacritty_screen.rs"),original("ghostty/snapshot.rs")
probe=r'''
mod screen;
use screen::{Run,Style,push_cell,trim};
mod al {use super::Run; AL_TRIM }
mod gh {use super::Run; GH_TRIM }
fn main() {
    let mut count=0;
    for ghost in [false,true] { for b in 0..64 { for period in 1..=8 { for n in 1..=64 {
        let mut old=Vec::<Run>::new();
        let mut new=Vec::<Run>::new();
        let mut x=0;
        for i in 0..n {
            let width=if i%11==0 {2} else {1};
            let t=if width==2 {"界"} else {["a","Я","e\u{301}"," "," "][i%5]};
            let style=Style{foreground:[((i/period)%2) as u8;3],background:(b&1>0).then_some([3;3]),
                bold:b&2>0,italic:b&4>0,underline:b&8>0,strike:b&16>0};
            if b&32>0 && i%7==0 { x+=1; }
            let append_cell=|dst:&mut String|dst.extend(t.chars());
            if ghost {
                let out=&mut old;
                let text=t.to_owned();
                GH_PUSH
                push_cell(&mut new,x,width,style,text.len(),|s|s.push_str(&text));
            } else {
                let row=&mut old;
                AL_PUSH
                push_cell(&mut new,x,width,style,0,append_cell);
            }
            x+=width;
        }
        if ghost {gh::trim(&mut old)} else {al::trim(&mut old)}
        trim(&mut new);
        assert_eq!(old,new);
        for (a,b) in old.iter().zip(&new){assert_eq!(a.text.capacity(),b.text.capacity())}
        count+=1;
    }}}}
    println!("{count} OK");
}
'''
probe=probe.replace("AL_TRIM","pub "+part(a,"fn trim(","fn style("))
probe=probe.replace("GH_TRIM","pub "+g[g.index("fn trim("):])
probe=probe.replace("AL_PUSH",part(a,"match row.last_mut()", "\n    }\n    for row").replace("point.column.0","x"))
probe=probe.replace("GH_PUSH",part(g,"match out.last_mut()", "x += 1; // The following"))
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)
    (p/"screen.rs").write_bytes((root/"screen.rs").read_bytes())
    (p/"check.rs").write_text(probe)
    sp.run(["rustc","--edition=2024","-Adead_code","check.rs"],cwd=d,check=True)
    sp.run([p/"check"],check=True)
```
