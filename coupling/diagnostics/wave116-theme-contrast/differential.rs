use std::rc::Rc;
use gpui_kit::component::{Theme, ThemeConfig, ThemeSet};
#[path="A/src/ui/theme/palette.rs"] mod old;
#[path="B/src/ui/theme/palette.rs"] mod new;
mod ui {pub mod kit {include!("kit.rs");}}

fn configs() -> Vec<ThemeConfig> {
    let mut sources=vec![
        include_str!("src/ui/theme/proteus.json"),
        include_str!("src/ui/theme/palettes/ayu.json"),
        include_str!("src/ui/theme/palettes/catppuccin.json"),
        include_str!("src/ui/theme/palettes/claude.json"),
        include_str!("src/ui/theme/palettes/everforest.json"),
        include_str!("src/ui/theme/palettes/gruvbox.json"),
        include_str!("src/ui/theme/palettes/solarized.json"),
        include_str!("src/ui/theme/palettes/tokyonight.json"),
    ];
    sources.push(r##"{"themes":[{"name":"Synthetic dim text","mode":"dark","colors":{
        "background":"#888888","foreground":"#999999","muted.foreground":"#999999","group_box.foreground":"#888888","danger.background":"#4b2929","danger.foreground":"#f4a29a"
    }},{"name":"Synthetic light with limited fields","mode":"light","colors":{"background":"#f1f4f0","foreground":"#c0c0c0","popover.foreground":"#dedede"}}]}"##);
    sources.into_iter().flat_map(|raw|serde_json::from_str::<ThemeSet>(raw).unwrap().themes).collect()
}
fn bases(configs:&[ThemeConfig])->(Rc<ThemeConfig>,Rc<ThemeConfig>){
    let pick=|dark| Rc::new(configs.iter().find(|x| x.mode.is_dark()==dark).unwrap().clone());
    (pick(true),pick(false))
}
#[test]
fn same_color_tokens_and_report_across_light_and_dark(){
    let configs=configs(); let (dark,light)=bases(&configs);
    let a=old::Palette::new(&dark,&light);
    let b=new::Palette::new(&dark,&light);
    let mut aa=Theme::default(); let mut bb=Theme::default();
    let mut checked=0; let mut issues=0;
    for pick in [&configs[..],&configs[..]]{
        for config in pick {
            let config=Rc::new(config.clone());
            aa.apply_config(&config); bb.apply_config(&config);
            a.apply(&mut aa); b.apply(&mut bb);
            assert_eq!(aa.colors,bb.colors,"{}",config.name);
            assert_eq!(aa.tokens,bb.tokens,"{}",config.name);
            assert_eq!(format!("{:?}",aa.highlight_theme),format!("{:?}",bb.highlight_theme),"{}",config.name);
            let x=a.issues(&config).into_iter().map(|i|(i.role,i.ratio.to_bits(),i.repaired)).collect::<Vec<_>>();
            let y=b.issues(&config).into_iter().map(|i|(i.role,i.ratio.to_bits(),i.repaired)).collect::<Vec<_>>();
            assert_eq!(x,y,"{}",config.name);
            issues+=x.len(); checked+=1;
        }
    }
    assert!(issues>0);
    eprintln!("palettes={} applications={checked} identical_issue_rows={issues}",configs.len());
}

#[path="A/measured.rs"] mod measured_a;
#[path="B/measured.rs"] mod measured_b;

#[test]
fn apply_skips_diagnostic_ratios_but_issues_keeps_the_original_work() {
    let configs=configs(); let (dark,light)=bases(&configs);
    let a=measured_a::Palette::new(&dark,&light);
    let b=measured_b::Palette::new(&dark,&light);
    let mut before=0; let mut after=0; let mut reports=0;
    for config in configs {
        let config=Rc::new(config);
        let mut left=Theme::default();let mut right=Theme::default();
        left.apply_config(&config);right.apply_config(&config);
        a.apply(&mut left); b.apply(&mut right);
        before+=measured_a::take_ratio_count();
        after+=measured_b::take_ratio_count();
        assert_eq!(left.colors,right.colors);
        let left=a.issues(&config).into_iter().map(|i|(i.role,i.ratio.to_bits(),i.repaired)).collect::<Vec<_>>();
        let right=b.issues(&config).into_iter().map(|i|(i.role,i.ratio.to_bits(),i.repaired)).collect::<Vec<_>>();
        assert_eq!(left,right);
        let l=measured_a::take_ratio_count();
        let r=measured_b::take_ratio_count();
        assert_eq!(l,r);
        reports+=l;
    }
    assert!(before>0);
    assert_eq!(after,0);
    assert_eq!(reports,before);
    eprintln!("apply_diagnostic_ratio_checks={before}->{after}; explicit_report_ratio_checks={reports}");
}
