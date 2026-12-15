// Build against the exact markdown crate in the workspace lockfile.
use markdown::{Options, ParseOptions, mdast::Node, to_html_with_options, to_mdast};
const URL: &str = "https://example.org/x";
const PROSE: &str = "[A][late label] [B][late> label] [C][late > label] [D][late>label] [E][late> > label] [F][red green blue] [G][red greenblue] [H][redgreen blue] [I][redgreenblue] [J][red green blue yellow] [K][redgreen blue yellow] [L][redgreenblue yellow]";

fn definition(n: &Node) -> Option<&markdown::mdast::Definition> {
    match n {
        Node::Definition(d) => Some(d),
        _ => n.children()?.iter().find_map(definition),
    }
}

fn links(text: &str) -> String {
    let html = to_html_with_options(text, &Options::gfm()).unwrap();
    "ABCDEFGHIJKL"
        .chars()
        .filter(|c| html.contains(&format!("<a href=\"{URL}\">{c}</a>")))
        .collect()
}

fn main() {
    let mut options = ParseOptions::gfm();
    options.constructs.math_flow = true;
    for gap in ["", "~~~txt\nX\n~~~\n\n"] {
        let sample =
            format!("[red green blue]: {URL}\n\n{gap}[F][red green blue] [I][redgreenblue]");
        assert_eq!(links(&sample), "F");
    }
    for eol in ["\n", "\r", "\r\n"] {
        for barrier in ["", "~~~txt\nX\n~~~\n\n"] {
            for note in [
                "[late\n label]",
                "> [late label]",
                "> [late\n> label]",
                "> [late> label]",
                "> [late\n>label]",
                "> > [late\n> > label]",
                "- [late\n  label]",
                "[red green blue]",
                "[red greenblue]",
                "[redgreen blue]",
                "[redgreenblue]",
                "[red green blue yellow]",
            ] {
                let text = format!("{note}: {URL}\n\n{barrier}{PROSE}").replace('\n', eol);
                let tree = to_mdast(&text, &options).unwrap();
                let d = definition(&tree).unwrap();
                // Fixed, ASCII-only destination; no title. No escaping needed in this corpus.
                let piece = if barrier.is_empty() {
                    text.as_str()
                } else {
                    PROSE
                };
                let header = format!("[{}]: <{URL}>\n\n{piece}", d.identifier);
                println!(
                    "{text:?}\t{:?}\t{}\t{}\t{}",
                    d.identifier,
                    links(&text),
                    links(&header),
                    u8::from(!barrier.is_empty())
                );
            }
        }
    }
}
