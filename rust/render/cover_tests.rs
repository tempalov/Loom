use super::*;
use crate::desktop::{
    glass::{loom_glass_supported, set_window_effects},
    media::tests::exclusive,
    stage::Stage,
};
use loom_render::{
    drawing::Fade, list::Surface, runtime::Display, scene_drawing::SceneDrawing, software,
};

const BLUR: u32 = 0;
const PLATE: [f64; 4] = [0.2, 0.4, 0.6, 1.];
const SHELL: Shell = Shell { frame: Frame { x: 8., y: 8., width: 40., height: 30. }, radii: [0.; 4], smooth: false };

fn shown(cover: Cover, t: Affine) -> Vec<u32> {
    let filter = BackdropFilter {
        blur: 6.,
        saturation: 1.,
        brightness: 0.,
        tone: [0.; 4],
        darken: [0.; 4],
        tint: [0.; 4],
        cover,
        corner: 0.,
    };
    let mut scene = Scene::default();
    scene.commands.push(drawing::Command { element: 0, instance: 0, step: Step::Backdrop { shell: SHELL, filter } });
    drawn(&scene, t)
}

fn drawn(scene: &Scene, t: Affine) -> Vec<u32> {
    let display = Display::default();
    let input = RuntimeFrame { display: &display, resources: &() };
    host::begin(super::super::rect(0., 0., 64., 64.), 1.);
    let mut batch = Batch::new(DisplayList::default(), true);
    page(&mut batch, input, scene, t, 1.).unwrap();
    let color = |fill: &host::Fill| {
        let host::Fill::Solid(ink) = fill else { panic!("expected one color") };
        u32::from(gpui::Rgba::from(*ink))
    };
    host::end()
        .items()
        .iter()
        .map(|item| match &item.shape {
            host::Shape::Backdrop(_) => BLUR,
            host::Shape::Quad(_, _, fill, ..) | host::Shape::Path(_, fill) => color(fill),
            _ => panic!("expected a blur or a plate"),
        })
        .collect()
}

#[test]
fn a_backdrop_is_a_plate_where_it_cannot_blur() {
    let _guard = exclusive();
    let effects = loom_glass_supported();
    set_window_effects(true);
    let mut local = Stage::default();
    host::swap(&mut local);
    let straight = Affine::IDENTITY;
    let mirrored = Affine { a: -1., tx: 56., ..straight };
    let turned = Affine { a: 0.8, b: 0.6, c: -0.6, d: 0.8, ..straight };
    let [solid, thin] = [packed(PLATE, 1.), packed(PLATE, 0.9)];
    let fade = Cover::Fade(Fade { edge: 8., rises: true });
    let found = [Cover::Material(PLATE), Cover::Plain(PLATE), Cover::Unknown(PLATE), fade]
        .map(|cover| [straight, mirrored, turned].map(|t| shown(cover, t)));
    host::swap(&mut local);
    set_window_effects(effects);
    let blur = vec![BLUR];
    assert_eq!(found[0], [blur.clone(), vec![solid], vec![solid]]);
    assert_eq!(found[1], [blur.clone(), vec![thin], vec![thin]]);
    assert_eq!(found[2], [vec![thin], vec![thin], vec![thin]]);
    assert_eq!(found[3], [blur, vec![], vec![]]);
}

#[test]
fn a_backdrop_has_the_pixels_of_the_window_without_one() {
    let _guard = exclusive();
    let effects = loom_glass_supported();
    set_window_effects(false);
    let plain = BackdropFilter {
        blur: 3.,
        saturation: 1.,
        brightness: 0.,
        tone: [0.; 4],
        darken: [0.; 4],
        tint: [0.; 4],
        cover: Cover::Plain(PLATE),
        corner: 0.,
    };
    let looks = [
        plain,
        BackdropFilter { saturation: 2.2, brightness: 0.1, tone: [1., 1., 1., 0.3], darken: [0.8, 0.8, 0.8, 1.], ..plain },
        BackdropFilter { saturation: 0.4, tint: [0., 1., 0., 0.5], ..plain },
        BackdropFilter { cover: Cover::Fade(Fade { edge: 12., rises: false }), ..plain },
        BackdropFilter { cover: Cover::Fade(Fade { edge: f64::INFINITY, rises: true }), ..plain },
    ];
    for filter in looks {
        let mut scene = Scene::default();
        let mut put = |step| scene.commands.push(drawing::Command { element: 0, instance: 0, step });
        for (x, color) in [(0., [1., 0., 0., 1.]), (24., [0., 0.25, 1., 1.]), (40., [1., 1., 0., 1.])] {
            let frame = Frame { x, y: 0., width: 64. - x, height: 64. };
            put(Step::Fill { shell: Shell { frame, ..SHELL }, color });
        }
        put(Step::Backdrop { shell: SHELL, filter });
        let mut local = Stage::default();
        host::swap(&mut local);
        let display = Display::default();
        let input = RuntimeFrame { display: &display, resources: &() };
        host::begin(super::super::rect(0., 0., 64., 64.), 1.);
        let mut batch = Batch::new(DisplayList::default(), true);
        page(&mut batch, input, &scene, Affine::IDENTITY, 1.).unwrap();
        let drawn = host::end();
        host::swap(&mut local);
        let host::Shape::Image(window) = &drawn.items().last().unwrap().shape else { panic!("expected a picture") };
        let window = window.data();
        let window = window.as_bytes(0).unwrap().as_chunks::<4>().0;
        let mut paint = || {
            let frame = Frame { width: 64., height: 64., ..Default::default() };
            let drawing = SceneDrawing::new(&scene, frame, &(), &display).unwrap();
            let surface = Surface { width: 64., height: 64., scale: 1., effects: true };
            let image = software::paint(surface, drawing.list(), &drawing.content).unwrap();
            scene.commands.pop();
            let rows = image.bgra().as_chunks::<4>().0.chunks_exact(64).skip(8).take(30);
            rows.flat_map(|row| row[8..48].to_vec()).collect::<Vec<_>>()
        };
        let [alone, below] = [paint(), paint()];
        assert_eq!([window.len(), below.len()], [alone.len(); 2]);
        for ((over, below), alone) in window.iter().zip(&below).zip(&alone) {
            let left = 255 - u32::from(over[3]);
            for channel in 0..4 {
                let shown = u32::from(over[channel]) + (u32::from(below[channel]) * left + 127) / 255;
                assert!(shown.abs_diff(alone[channel].into()) <= 1, "{over:?} {below:?} {alone:?} {filter:?}");
            }
        }
    }
    set_window_effects(effects);
}

#[test]
fn glass_is_a_plate_when_transparency_is_reduced() {
    let _guard = exclusive();
    let effects = loom_glass_supported();
    set_window_effects(true);
    let mut local = Stage::default();
    host::swap(&mut local);
    let mut scene = Scene::default();
    scene.commands.push(drawing::Command { element: 0, instance: 0, step: Step::Fill { shell: SHELL, color: PLATE } });
    let style = GlassStyle {
        lens: false,
        baked: false,
        dark: false,
        follows_system: true,
        radius: None,
        tint: None,
        strength: 0.3,
        border: false,
        shadow: false,
        force_blur: true,
        custom_tint: false,
        clip: false,
        clear: false,
    };
    scene.glass.push((TableRange { start: 0, count: 1 }, style));
    let found = [false, true].map(|reduced| {
        scene.set_reduced_transparency(reduced);
        drawn(&scene, Affine::IDENTITY)
    });
    host::swap(&mut local);
    set_window_effects(effects);
    assert_eq!(found, [vec![BLUR], vec![packed(PLATE, 1.)]]);
}
