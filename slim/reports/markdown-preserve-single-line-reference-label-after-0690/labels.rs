use markdown::{Options, to_html_with_options};
use serde_json::json;

const URL: &str = "https://example.org";
fn row(category: &str, source: String) {
    let full = to_html_with_options(&source, &Options::gfm()).unwrap();
    let mut labels = Vec::new();
    for link in full.split("<a href=\"").skip(1) {
        let (href, rest) = link.split_once('"').unwrap_or_default();
        let mark = rest.split_once('>').map(|(_, inner)| inner).unwrap_or_default()
            .split_once("</a>").map(|(text, _)| text).unwrap_or_default();
        if matches!(mark, "REF_A"|"REF_B"|"REF_C"|"REF_D") && href.starts_with(URL) {
            labels.push((mark,href));
        }
    }
    println!("{}", json!({"case":category,"source":source,"links":labels}));
}

fn main() {
    let labels = [
        ("ordinary", "dev", "d ev"),
        ("onegap", "red green", "redgreen"),
        ("three", "red green blue", "redgreenblue"),
        ("four", "red green blue orange", "redgreenblue orange"),
        ("leading", " red green", "redgreen"),
        ("trailing", " red green ", "redgreen"),
        ("tabs", "red\tgreen\tblue\t", "redgreenblue"),
        ("mixed", " \tred \t  green\t blue", "redgreenblue"),
        ("escaped-right", r"red\] green blue", r"red\]greenblue"),
        ("escaped-left", r"red\[ green blue", r"red\[greenblue"),
        ("escaped-slash", r"red\\ green blue", r"red\\greenblue"),
        ("escaped-mixed", r"red\\\] green blue", r"red\\\]greenblue"),
        ("case", "Red GREEN βlue", "REDGREENΒLUE"),
        ("unicode1", "Красный Зелёный Синий", "КрасныйЗелёныйСиний"),
        ("unicode2", "ẞ θ ϴ", "ssθΘ"),
        ("unicode3", "Σ σ ς", "ΣΣΣ"),
        ("entity1", "red&amp; green blue", "red&greenblue"),
        ("entity2", "red&#93; green blue", "red]greenblue"),
        ("entity3", "red&#32; green blue", "redgreenblue"),
        ("url punctuation", "red ^_! green", "red^_!green"),
        ("stars", "red *green* blue", "red*green*blue"),
        ("angle", "red> green blue", "red>greenblue"),
        ("double", "red     green     blue", "redgreenblue"),
        ("initial punctuation", "& red green blue", "&redgreenblue"),
        ("initial dash", "- red green blue", "-redgreenblue"),
    ];
    let layouts = ["", "> ", "- ", "> - "];
    let fences = ["", "~~~text\nx\n~~~\n\n"];
    for eol in ["\r", "\n", "\r\n"] {
        for leader in layouts {
            for barrier in fences {
                for (name,label,alias) in labels {
                    for variant in 0..3 {
                        let duplicate = if variant == 1 {
                            format!("{leader}[{label}]: {URL}/other \"second\"\n")
                        } else if variant == 2 {
                            format!("{leader}[{alias}]: {URL}/other\n")
                        } else { String::new() };
                        row(name,format!("{leader}[{label}]: <{URL}/right> \"title\"\n{duplicate}\n{barrier}[REF_A][{label}] [REF_B][{alias}]").replace('\n', eol));
                    }
                }
                for count in [994, 995, 996, 997, 998, 999, 1000, 1024] {
                    let label = format!("a b {}", "Z".repeat(count-4));
                    let alias = label.replace(' ', "");
                    row("boundary",format!("{leader}[{label}]: {URL}/right\n\n{barrier}[REF_A][{label}] [REF_B][{alias}]").replace('\n', eol));
                }
                for label in ["red\n green blue", "red\n> green blue", " red\n> \tgreen blue", "red\n  green blue"] {
                    row("multiline",format!("{leader}[{label}]: {URL}/right\n\n{barrier}[REF_A][red green blue] [REF_B][redgreenblue] [REF_C][red> green blue]").replace('\n',eol));
                }
            }
        }
    }
    for source in [
       "[REF_A][missing] x [REF_B](https://example.org/direct)",
       "~~~markdown\n[red green blue]: https://example.org/right\n~~~\n[REF_A][red green blue]",
       "[^note]: text\n\n[REF_A](https://example.org/direct) [^note]",
       "[red green blue]: https://example.org/right\n\n<<INLINE>>\n",
       "> paragraph\n> [red green blue]: https://example.org/right\n\n[REF_A][red green blue]",
    ] {
       row("negative", source.into());
    }
}
