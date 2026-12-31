use super::*;
pub(super) static LOADER: LazyLock<(async_channel::Sender<()>, async_channel::Receiver<()>)> =
    LazyLock::new(|| async_channel::bounded(1));

pub(super) fn open(
    name: SharedString,
    read: impl FnOnce() -> anyhow::Result<Vec<u8>> + Send + 'static,
    window: &mut Window,
    cx: &mut App,
) {
    open_with(name, read, decode::large_while_owned, window, cx);
}

/// A draft already owns the immutable original. Move its shared handle
/// into the worker, not another encoded buffer.
pub(super) fn open_shared(
    name: SharedString,
    source: Arc<Vec<u8>>,
    window: &mut Window,
    cx: &mut App,
) {
    open_with(
        name,
        move || Ok(source),
        decode::large_shared_while_owned,
        window,
        cx,
    );
}

pub(super) fn open_with<B: Send + 'static>(
    name: SharedString,
    read: impl FnOnce() -> anyhow::Result<B> + Send + 'static,
    decode: fn(B, &std::sync::Weak<()>) -> anyhow::Result<decode::Preview>,
    window: &mut Window,
    cx: &mut App,
) {
    tip::dismiss(window, cx);
    let view = cx.new(|_| Viewer {
        // The pending request belongs to the dialog, not the waiting task.
        // In particular, a retired draft must not keep its original alive
        // behind a different viewer's large decode.
        pending: Some(Box::new(move |alive| {
            load_while_owned(alive, read, |bytes| decode(bytes, alive))
        })),
        ..Viewer::default()
    });
    let target = view.downgrade();
    let alive = Arc::downgrade(&view.read(cx).owner);
    window.open_dialog(cx, move |dialog, window, _| {
        dialog
            // A nearly window-sized photo should not slide out from under
            // the pointer on close, especially while zoomed in.
            .entrance(dialog::DialogEntrance::Fade)
            .centered()
            .w(window.viewport_size().width * 0.95)
            .title(div().min_w_0().pr_8().child(faded(name.clone())))
            .child(view.clone())
    });
    cx.spawn(async move |cx| {
        let (enter, leave) = &*LOADER;
        if enter.send(()).await.is_err() {
            return;
        }
        if let Ok(Some(load)) = target.update(cx, |viewer, _| viewer.pending.take()) {
            let decoded = cx
                .background_executor()
                .spawn(async move { load(&alive) })
                .await;
            if let Some(decoded) = decoded {
                let _ = target.update(cx, |viewer, cx| {
                    viewer.result = Some(decoded.map(|p| Bitmap::new(p.image, Some(cx))).map_err(
                        |error| format!("Не удалось открыть изображение: {error}").into(),
                    ));
                    cx.notify();
                });
            }
        }
        let _ = leave.try_recv();
    })
    .detach();
}

// Do not start a costly decode if the dialog retired during its read.
// This is a best-effort check at phase boundaries, not cancellation of I/O.
// Animated decoders additionally check ownership between frames.
fn load_while_owned<T, B>(
    alive: &std::sync::Weak<()>,
    read: impl FnOnce() -> anyhow::Result<B>,
    decode: impl FnOnce(B) -> anyhow::Result<T>,
) -> Option<anyhow::Result<T>> {
    if alive.strong_count() == 0 {
        return None;
    }
    let bytes = read();
    if alive.strong_count() == 0 {
        return None;
    }
    let result = bytes.and_then(decode);
    (alive.strong_count() != 0).then_some(result)
}

type PendingLoad =
    Box<dyn FnOnce(&std::sync::Weak<()>) -> Option<anyhow::Result<decode::Preview>> + Send>;

#[derive(Default)]
struct Viewer {
    pending: Option<PendingLoad>,
    owner: Arc<()>,
    result: Option<Result<Arc<Bitmap>, SharedString>>,
}


impl Render for Viewer {
    fn render(&mut self, _: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        div().child(match &self.result {
            None => "loading".into(),
            Some(Err(s)) => s.clone(),
            Some(Ok(b)) => format!("loaded {}",b.0).into(),
        })
    }
}
