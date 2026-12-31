struct Offer<'a> {
    name: &'a str,
    route: Option<&'a ModelOption>,
    label: &'a str,
    description: &'a Option<String>,
}

