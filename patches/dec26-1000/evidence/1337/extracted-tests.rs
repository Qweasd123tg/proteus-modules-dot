use gpui::*;
const RETAIN_SHAPED_LABEL_BYTES: usize = 4 * 1024;

pub struct PreparedLine {
    line: ShapedLine,
    run: TextRun,
    font_size: Pixels,
    generation: usize,
}

impl PreparedLine {
    #[inline(never)]
    fn take_current(
        slot: &mut Option<Box<Self>>,
        run: &TextRun,
        font_size: Pixels,
        generation: impl FnOnce() -> usize,
    ) -> Option<ShapedLine> {
        let prepared = slot.take()?;
        // The inherited paint style or font database can change after layout.
        // A second prepaint (e.g. autoscroll) uses the ordinary cache lookup.
        (prepared.font_size == font_size
            && prepared.run == *run
            && prepared.generation == generation())
        .then(|| prepared.line)
    }
}

#[cfg(test)]
mod prepared_line_tests {
    use super::*;
    use std::sync::Arc;

    #[::core::prelude::v1::test]
    fn large_label_reuses_only_the_first_exact_style_and_font_generation() {
        let database = Arc::new(TextSystem::new(Arc::new(NoopTextSystem::new())));
        let system = WindowTextSystem::new(database.clone());
        let text: SharedString = "a🦀β".repeat(RETAIN_SHAPED_LABEL_BYTES).into();
        let run = TextRun {
            len: text.len(),
            font: font("fixture"),
            color: black(),
            ..Default::default()
        };
        let font_size = px(14.);
        let prepare = || {
            Some(Box::new(PreparedLine {
                line: system.shape_line(text.clone(), font_size, std::slice::from_ref(&run), None),
                run: run.clone(),
                font_size,
                generation: database.font_database_generation(),
            }))
        };
        let current_generation = || database.font_database_generation();
        let mut cached = prepare();
        let expected = system.shape_line(text.clone(), font_size, &[run.clone()], None);
        let result =
            PreparedLine::take_current(&mut cached, &run, font_size, current_generation).unwrap();
        assert_eq!(format!("{result:?}"), format!("{expected:?}"));
        assert!(
            PreparedLine::take_current(&mut cached, &run, font_size, current_generation,).is_none()
        );

        for other in [
            TextRun {
                color: white(),
                ..run.clone()
            },
            TextRun {
                font: run.font.clone().bold(),
                ..run.clone()
            },
        ] {
            assert!(
                PreparedLine::take_current(&mut prepare(), &other, font_size, current_generation,)
                    .is_none()
            );
        }
        assert!(
            PreparedLine::take_current(
                &mut prepare(),
                &run,
                font_size + px(1.),
                current_generation,
            )
            .is_none()
        );
        let mut stale = prepare();
        database.add_fonts(Vec::new()).unwrap();
        assert!(
            PreparedLine::take_current(&mut stale, &run, font_size, current_generation,).is_none()
        );
    }
}
