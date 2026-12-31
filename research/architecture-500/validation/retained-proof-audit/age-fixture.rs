const AGE_UNITS: [(i64, &str); 6] = [
    (86400 * 365, "г"),
    (86400 * 30, "мес"),
    (86400 * 7, "нед"),
    (86400, "дн"),
    (3600, "ч"),
    (60, "мин"),
];

fn age(seconds: f64, now: f64) -> Option<(i64, &'static str)> {
    let delta = ((now - seconds) as i64).max(0);
    for (size, unit) in AGE_UNITS {
        if delta >= size {
            return Some((delta / size, unit));
        }
    }
    None
}

/// Conservative end of the current displayed age's interval. The arithmetic
/// only proposes an endpoint; the existing formatter must certify it.
/// Age buckets never recur as a finite wall clock moves forward.
fn age_valid_until(
    seconds: f64,
    now: f64,
    current: Option<(i64, &'static str)>,
) -> f64 {
    // Outside f64's exact integer range, keep the original comparison.
    const EXACT_INTEGER_LIMIT: f64 = (1_u64 << 53) as f64;
    if !(seconds.abs() < EXACT_INTEGER_LIMIT && now.abs() < EXACT_INTEGER_LIMIT) {
        return now;
    }
    let next = match current {
        None => AGE_UNITS.last().unwrap().0,
        Some((amount, unit)) => {
            let Some(index) = AGE_UNITS.iter().position(|(_, name)| *name == unit) else {
                return now;
            };
            let Some(delta) = amount.checked_add(1).and_then(|n| n.checked_mul(AGE_UNITS[index].0)) else {
                return now;
            };
            // A higher unit can begin before the next multiple of this unit.
            if index == 0 { delta } else { delta.min(AGE_UNITS[index - 1].0) }
        }
    };
    let candidate = (seconds + next as f64).next_down();
    if candidate.abs() < EXACT_INTEGER_LIMIT && candidate >= now && age(seconds, candidate) == current {
        candidate
    } else {
        now
    }
}
fn rng(x:&mut u64)->u64{*x^=*x<<13;*x^=*x>>7;*x^=*x<<17;*x}
fn main(){let mut seed=0xdca78e11afaffd77u64;let mut certificates=0u64;let mut fallbacks=0u64;let mut checks=0u64;for i in 0..1_000_000usize{
 let seconds=match i%5{0=>f64::from_bits(rng(&mut seed)),1=>(rng(&mut seed) as i64) as f64/1024.,2=>(rng(&mut seed) as i64) as f64/1e9,3=>(rng(&mut seed)%1800000000)as f64+(rng(&mut seed)%1024)as f64/1024.,_=>0.};
 let unit=AGE_UNITS[rng(&mut seed)as usize%6].0;let delta=match i%4{0=>(rng(&mut seed)%10000)as f64*unit as f64,1=>(rng(&mut seed)%100000000000)as f64/1024.,2=>-((rng(&mut seed)%1_000_000)as f64)/1024.,_=>f64::from_bits(rng(&mut seed))};
 let boundary=seconds+delta;let now=match i%3{0=>boundary,1=>boundary.next_up(),_=>boundary.next_down()};
 if !now.is_finite(){continue}let current=age(seconds,now);let until=age_valid_until(seconds,now,current);assert!(until>=now,"seconds={seconds} now={now} until={until}");if until>now{certificates+=1}else{fallbacks+=1};
 for at in [now,now.next_up().min(until),now+(until-now)*0.25,now+(until-now)*0.5,now+(until-now)*0.75,until.next_down().max(now),until]{assert_eq!(age(seconds,at),current,"seconds={seconds} now={now} until={until} at={at}");checks+=1;}
}println!("certificates={certificates} fallbacks={fallbacks} sampled_exact_checks={checks}")}
