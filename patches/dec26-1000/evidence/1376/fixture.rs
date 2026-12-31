use opencode_api::generated::*;use std::{collections::{HashMap,HashSet},hint::black_box};
mod dialogs{pub mod model {use super::super::*;pub fn is_free(model: &ModelInfo) -> bool {
    !model.cost.is_empty() && model.cost.iter().all(|cost| cost.input == 0.0)
}}}
/// One limit on a model (`ModelLimit`).
#[derive(Clone, Debug, PartialEq)]
pub struct ModelLimit {
    pub budget: UsageLimitsBudget,
    pub spent: f64,
    pub left: f64,
}

/// What a model has left (`ModelUsage`): the limit closest to running out sets it.
#[derive(Clone, Debug, PartialEq)]
pub struct ModelUsage {
    pub left: f64,
    pub reached: bool,
    pub resets_at: f64,
    /// Every limit on the model, the one that sets `left` first.
    pub limits: Vec<ModelLimit>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Level {
    Plenty,
    Low,
    Out,
    Reached,
}

pub fn served_by_console(provider: Option<&ProviderInfo>) -> bool {
    provider.is_some_and(|provider| {
        provider.integration_id.as_ref().is_some_and(|id| id.0 == "opencode") && provider.id.0 != "opencode-go"
    })
}

struct MatchedLimit<'a> {
    budget: &'a UsageLimitsBudget,
    spent: f64,
    left: f64,
}

/// One budget matcher for compact overview rows and the explicit model detail.
fn matching_limits<'a>(
    info: &'a UsageLimitsInfo,
    model: &'a ModelInfo,
    provider: Option<&'a ProviderInfo>,
) -> impl Iterator<Item = MatchedLimit<'a>> {
    let budgets: &[_] = if crate::dialogs::model::is_free(model) { &[] } else { &info.budgets };
    let limit = |budget: &'a UsageLimitsBudget, spent: f64| MatchedLimit {
        budget,
        spent,
        left: (budget.limit - spent).max(0.0),
    };
    budgets.iter().filter_map(move |budget| {
        if matches!(budget.coverage, UsageLimitsBudgetCoverage::All) {
            return served_by_console(provider).then(|| limit(budget, budget.spent));
        }
        let entry =
            budget.models.iter().find(|item| item.provider_id.0 == model.provider_id.0 && item.model_id == model.id)?;
        let spent =
            if matches!(budget.per, UsageLimitsBudgetPer::Model) { entry.spent.unwrap_or(0.0) } else { budget.spent };
        Some(limit(budget, spent))
    })
}

#[derive(Clone, Copy)]
struct Summary {
    left: f64,
    reached: bool,
    resets_at: f64,
}

impl Summary {
    fn of(budget: &UsageLimitsBudget, spent: f64) -> Self {
        Self {
            left: (budget.limit - spent).max(0.0),
            reached: spent >= budget.limit,
            resets_at: f64::INFINITY.min(budget.resets_at),
        }
    }

    fn merge(self, other: Self) -> Self {
        Self {
            left: if other.left.total_cmp(&self.left).is_lt() { other.left } else { self.left },
            reached: self.reached || other.reached,
            resets_at: self.resets_at.min(other.resets_at),
        }
    }
}

#[derive(Default)]
struct CatalogUsage<'a> {
    all: Option<Summary>,
    by_model: HashMap<(&'a str, &'a str), Summary>,
}

impl<'a> CatalogUsage<'a> {
    fn new(info: &'a UsageLimitsInfo) -> Self {
        let mut catalog = Self::default();
        let mut seen = HashSet::new();
        for budget in &info.budgets {
            if matches!(budget.coverage, UsageLimitsBudgetCoverage::All) {
                let summary = Summary::of(budget, budget.spent);
                catalog.all = Some(catalog.all.map_or(summary, |previous| previous.merge(summary)));
                continue;
            }
            // The detailed matcher uses only the first entry for a model in each budget.
            seen.clear();
            for item in &budget.models {
                let key = (item.provider_id.0.as_str(), item.model_id.as_str());
                if seen.insert(key) {
                    let spent = if matches!(budget.per, UsageLimitsBudgetPer::Model) {
                        item.spent.unwrap_or(0.0)
                    } else {
                        budget.spent
                    };
                    let summary = Summary::of(budget, spent);
                    catalog.by_model.entry(key).and_modify(|old| *old = old.merge(summary)).or_insert(summary);
                }
            }
        }
        catalog
    }

    fn get(&self, model: &ModelInfo, provider: Option<&ProviderInfo>) -> Option<Summary> {
        if crate::dialogs::model::is_free(model) {
            return None;
        }
        let own = self.by_model.get(&(model.provider_id.0.as_str(), model.id.as_str())).copied();
        match (own, if served_by_console(provider) { self.all } else { None }) {
            (Some(own), Some(all)) => Some(own.merge(all)),
            (own, all) => own.or(all),
        }
    }
}

pub fn model_usage(info: &UsageLimitsInfo, model: &ModelInfo, provider: Option<&ProviderInfo>) -> Option<ModelUsage> {
    let mut limits: Vec<_> = matching_limits(info, model, provider)
        .map(|item| ModelLimit { budget: item.budget.clone(), spent: item.spent, left: item.left })
        .collect();
    limits.sort_by(|a, b| a.left.total_cmp(&b.left));
    let binding = limits.first()?;
    Some(ModelUsage {
        left: binding.left,
        reached: limits.iter().any(|item| item.spent >= item.budget.limit),
        resets_at: limits.iter().map(|item| item.budget.resets_at).fold(f64::INFINITY, f64::min),
        limits,
    })
}

fn model_summary(
    info: &UsageLimitsInfo,
    model: &ModelInfo,
    provider: Option<&ProviderInfo>,
) -> Option<Summary> {
    matching_limits(info, model, provider)
        .map(|item| Summary::of(item.budget, item.spent))
        .reduce(Summary::merge)
}

/// Sidebar uses a compact amount/color, not the owned list of covered models.
pub(crate) fn sidebar_limit_label(
    info: &UsageLimitsInfo,
    model: &ModelInfo,
    provider: Option<&ProviderInfo>,
) -> Option<(String, bool)> {
    let usage = model_summary(info, model, provider)?;
    Some((
        format_dollars(usage.left),
        matches!(usage_level(usage.left, usage.reached, model), Level::Out | Level::Reached),
    ))
}

/// The prompt uses just the tightest balance and whether any matching limit
/// is reached. Borrow the budget's covered-model list instead of cloning it.
pub(crate) fn prompt_limit_label(
    info: &UsageLimitsInfo,
    model: &ModelInfo,
    provider: Option<&ProviderInfo>,
) -> Option<(String, bool)> {
    let usage = model_summary(info, model, provider)?;
    match usage_level(usage.left, usage.reached, model) {
        Level::Plenty => None,
        Level::Reached => Some(("Limit reached".to_owned(), true)),
        level => Some((format!("{} left", format_dollars(usage.left)), level == Level::Out)),
    }
}

pub fn level(usage: &ModelUsage, model: &ModelInfo) -> Level {
    usage_level(usage.left, usage.reached, model)
}

fn usage_level(left: f64, reached: bool, model: &ModelInfo) -> Level {
    if reached || left <= 0.0 {
        return Level::Reached;
    }
    let request = model.limit.context as f64 / 1_000_000.0 * model.cost.first().map_or(0.0, |cost| cost.input);
    if left < request {
        return Level::Out;
    }
    if left < request * 3.0 {
        return Level::Low;
    }
    Level::Plenty
}

/// `formatDollars`: whole amounts without cents, and a sliver as `<$0.01`.
pub fn format_dollars(value: f64) -> String {
    if value > 0.0 && value < 0.01 {
        return "<$0.01".into();
    }
    let negative = value < 0.0;
    let text = if value.fract() == 0.0 { format!("{:.0}", value.abs()) } else { format!("{:.2}", value.abs()) };
    let (whole, cents) = text.split_once('.').map_or((text.as_str(), None), |(w, c)| (w, Some(c)));
    let mut grouped = String::new();
    for (index, digit) in whole.chars().enumerate() {
        if index > 0 && (whole.len() - index) % 3 == 0 {
            grouped.push(',');
        }
        grouped.push(digit);
    }
    let sign = if negative { "-" } else { "" };
    match cents {
        Some(cents) => format!("{sign}${grouped}.{cents}"),
        None => format!("{sign}${grouped}"),
    }
}

fn limit_models(budget: &UsageLimitsBudget) -> String {
    if matches!(budget.coverage, UsageLimitsBudgetCoverage::All) {
        return "All models".into();
    }
    let vendors = (!budget.vendors.is_empty()).then(|| list(&budget.vendors));
    let price = budget.input_price_at_least.map(|price| format!("{} per 1M", format_dollars(price)));
    match (vendors, price) {
        (Some(vendors), Some(price)) => format!("{vendors} models over {price}"),
        (Some(vendors), None) => format!("All {vendors} models"),
        (None, Some(price)) => format!("Models over {price}"),
        (None, None) => {
            let names: Vec<&str> = budget.models.iter().take(3).map(|model| model.name.as_str()).collect();
            if budget.models.len() > 3 {
                return format!("{} +{} more", names.join(", "), budget.models.len() - 3);
            }
            names.join(", ")
        }
    }
}
fn list(items: &[String]) -> String {
    match items {
        [] => String::new(),
        [one] => one.clone(),
        [a, b] => format!("{a} and {b}"),
        [rest @ .., last] => format!("{}, and {last}", rest.join(", ")),
    }
}
fn old_limit_models(budget: &UsageLimitsBudget) -> String {
    if matches!(budget.coverage, UsageLimitsBudgetCoverage::All) {
        return "All models".into();
    }
    let vendors = (!budget.vendors.is_empty()).then(|| list(&budget.vendors));
    let price = budget.input_price_at_least.map(|price| format!("{} per 1M", format_dollars(price)));
    match (vendors, price) {
        (Some(vendors), Some(price)) => format!("{vendors} models over {price}"),
        (Some(vendors), None) => format!("All {vendors} models"),
        (None, Some(price)) => format!("Models over {price}"),
        (None, None) => {
            let names: Vec<&str> = budget.models.iter().map(|model| model.name.as_str()).collect();
            if names.len() > 3 {
                return format!("{} +{} more", names[..3].join(", "), names.len() - 3);
            }
            names.join(", ")
        }
    }
}
mod prompt_label_tests {
    use super::*;
    use serde_json::json;

    pub fn model() -> ModelInfo {
        serde_json::from_value(json!({
            "id":"chat","modelID":"chat","providerID":"opencode","name":"Chat","enabled":true,
            "status":"active","capabilities":{"tools":true,"input":["text"],"output":["text"]},
            "cost":[{"input":10.0,"output":30.0,"cache":{"read":0,"write":0}}],
            "limit":{"context":200000,"output":32000},"time":{"released":0},"variants":[],
        })).unwrap()
    }

    pub fn provider(id: &str) -> ProviderInfo {
        serde_json::from_value(json!({
            "id":id,"name":"Provider","integrationID":"opencode","activation":"auto","package":"@test",
        })).unwrap()
    }

    pub fn limits() -> UsageLimitsInfo {
        serde_json::from_value(json!({
            "workspace":{"id":"workspace","usageURL":"https://example.invalid"},
            "budgets":[
                {"id":"all","limit":10,"spent":1,"scope":"each","per":"set","coverage":"all",
                    "models":[],"vendors":[],"picked":false,"shared":false,"resetsAt":1},
                {"id":"model","limit":10,"spent":2,"scope":"each","per":"model","coverage":"models",
                    "models":[{"providerID":"opencode","modelID":"chat","name":"Chat","spent":3},
                              {"providerID":"opencode","modelID":"chat","name":"Duplicate","spent":99}],
                    "vendors":[],"picked":false,"shared":false,"resetsAt":2},
            ],
        })).unwrap()
    }

    fn detailed_label(info: &UsageLimitsInfo, model: &ModelInfo, provider: Option<&ProviderInfo>) -> Option<(String,bool)> {
        let usage = model_usage(info, model, provider)?;
        match level(&usage, model) {
            Level::Plenty => None,
            Level::Reached => Some(("Limit reached".to_owned(),true)),
            level => Some((format!("{} left", format_dollars(usage.left)),level == Level::Out)),
        }
    }

    #[test]
    fn limit_model_names_only_need_the_first_three_and_the_total() {
        let mut info = limits();
        let budget = &mut info.budgets[1];
        let template = budget.models[0].clone();
        for len in [0, 1, 2, 3, 4, 1024] {
            budget.models = (0..len).map(|i| {
                let mut item = template.clone();
                item.name = format!("model-{i}");
                item
            }).collect();
            let all: Vec<&str> = budget.models.iter().map(|model| model.name.as_str()).collect();
            let expected = if len > 3 { format!("{} +{} more", all[..3].join(", "), len - 3) } else { all.join(", ") };
            assert_eq!(limit_models(budget), expected);
        }
    }

    #[test]
    fn prompt_label_matches_the_complete_detailed_limits() {
        let (console,go) = (provider("opencode"),provider("opencode-go"));
        let mut model=model();
        for cost in [0.0,1.0,10.0,f64::NAN] {
            model.cost[0].input=cost;
            for spent in [-0.0,0.0,4.0,8.0,8.01,9.999,10.0,11.0,f64::NAN,f64::INFINITY,f64::NEG_INFINITY] {
                for shared in [false,true] {
                    let mut info=limits();
                    info.budgets[0].spent=spent;
                    info.budgets[1].models[0].spent=Some(spent);
                    if shared {info.budgets[1].per=UsageLimitsBudgetPer::Set;info.budgets[1].spent=spent;}
                    for provider in [None,Some(&console),Some(&go)] {
                        assert_eq!(prompt_limit_label(&info,&model,provider),detailed_label(&info,&model,provider));
                        let expected = model_usage(&info, &model, provider).map(|usage| (
                            format_dollars(usage.left), matches!(level(&usage, &model), Level::Out | Level::Reached),
                        ));
                        assert_eq!(sidebar_limit_label(&info, &model, provider), expected);

                    }
                    info.budgets.clear();
                    assert_eq!(prompt_limit_label(&info,&model,Some(&console)),None);
                }
            }
        }
    }
}

fn input(entries:usize,budgets:usize)->UsageLimitsInfo{
 let mut info=prompt_label_tests::limits();let mut base=info.budgets.remove(1);let sample=base.models[0].clone();
 base.models=(0..entries).map(|i|{let mut item=sample.clone();item.model_id=if i==0{"chat".into()}else{format!("model-{i}")};item.name=format!("model title {i}");item}).collect();
 info.budgets=(0..budgets).map(|i|{let mut b=base.clone();b.id=format!("budget-{i}");b}).collect();
 info.workspace.name=Some("workspace".into());info.go=Some(UsageLimitsGo::default());info
}
#[inline(never)]fn old_go(state:&Option<Option<UsageLimitsInfo>>)->Option<UsageLimitsGo>{state.clone().flatten().and_then(|info|info.go.clone())}
#[inline(never)]fn new_go(state:&Option<Option<UsageLimitsInfo>>)->Option<UsageLimitsGo>{state.as_ref().map(|info|info.as_ref()).flatten().and_then(|info|info.go.clone())}
#[inline(never)]fn old_header(state:&Option<Option<UsageLimitsInfo>>)->Option<Option<(Option<String>,bool)>>{state.clone().map(|info|info.map(|info|(info.workspace.name.clone(),info.go.is_some())))}
#[inline(never)]fn new_header(state:&Option<Option<UsageLimitsInfo>>)->Option<Option<(Option<String>,bool)>>{state.as_ref().map(|info|info.as_ref()).map(|info|info.map(|info|(info.workspace.name.clone(),info.go.is_some())))}
#[inline(never)]fn old_sidebar(info:&UsageLimitsInfo,model:&ModelInfo,provider:&ProviderInfo)->Option<(String,bool)>{let info=info.clone();let usage=model_usage(&info,model,Some(provider))?;Some((format_dollars(usage.left),matches!(level(&usage,model),Level::Out|Level::Reached)))}
#[inline(never)]fn new_sidebar(info:&UsageLimitsInfo,model:&ModelInfo,provider:&ProviderInfo)->Option<(String,bool)>{let info=info.clone();sidebar_limit_label(&info,model,Some(provider))}
#[inline(never)]fn old_catalog(info:&UsageLimitsInfo,model:&ModelInfo,provider:&ProviderInfo)->Option<f64>{let info=info.clone();let catalog=CatalogUsage::new(&info);catalog.get(model,Some(provider)).map(|u|u.left)}
#[inline(never)]fn new_catalog(info:&UsageLimitsInfo,model:&ModelInfo,provider:&ProviderInfo)->Option<f64>{let catalog=CatalogUsage::new(info);catalog.get(model,Some(provider)).map(|u|u.left)}
#[test]fn same_projection(){for state in [None,Some(None),Some(Some(input(0,0))),Some(Some(input(4,1))),Some(Some(input(2048,4)))]{assert_eq!(old_go(&state),new_go(&state));assert_eq!(old_header(&state),new_header(&state));if let Some(Some(info))=state{let model=prompt_label_tests::model();let provider=prompt_label_tests::provider("opencode");assert_eq!(old_sidebar(&info,&model,&provider),new_sidebar(&info,&model,&provider));assert_eq!(old_catalog(&info,&model,&provider),new_catalog(&info,&model,&provider));for budget in &info.budgets{assert_eq!(old_limit_models(budget),limit_models(budget));}}}}
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
fn main(){let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let entries:usize=a[2].parse().unwrap();let budgets:usize=a[3].parse().unwrap();let kind=&a[4];let loops:usize=a[5].parse().unwrap();let state=Some(Some(input(entries,budgets)));let info=state.as_ref().unwrap().as_ref().unwrap();let model=prompt_label_tests::model();let provider=prompt_label_tests::provider("opencode");
 let before=memory();let t=std::time::Instant::now();for _ in 0..loops{ match kind.as_str(){
 "go"=>{let f=if old{old_go}else{new_go};black_box(f(black_box(&state)));},
 "header"=>{let f=if old{old_header}else{new_header};black_box(f(black_box(&state)));},
 "sidebar"=>{let f=if old{old_sidebar}else{new_sidebar};black_box(f(black_box(info),black_box(&model),black_box(&provider)));},
 "catalog"=>{let f=if old{old_catalog}else{new_catalog};black_box(f(black_box(info),black_box(&model),black_box(&provider)));},
 "names"=>{let f=if old{old_limit_models}else{limit_models};black_box(f(black_box(&info.budgets[0])));},
 _=>panic!()
 }}let ns=t.elapsed().as_nanos();let after=memory();println!("{ns} {} {} {} {}",before.0,before.1,after.0,after.1);}
