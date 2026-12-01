"""GUI smoke tests (SDL dummy video driver - no window needed)."""

import pytest

pygame = pytest.importorskip("pygame")

from traffic_agent.agent import TableDrivenAgent  # noqa: E402
from traffic_agent.baseline import FixedTimeController  # noqa: E402
from traffic_agent.gui.app import TrafficApp  # noqa: E402


@pytest.fixture
def app():
    a = TrafficApp(seed=1)
    yield a
    pygame.quit()


def key(app, k):
    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""))


def test_app_renders_and_runs(app):
    app.draw()
    key(app, pygame.K_SPACE)
    assert app.running
    for _ in range(60):
        app.advance(1 / 30)
    app.draw()
    assert app.sim.time > 1.0
    assert app.agent.last_decision is not None


def test_controls(app):
    d0 = app.sim.density
    key(app, pygame.K_UP)
    assert app.sim.density == d0 + 1
    key(app, pygame.K_DOWN)
    assert app.sim.density == d0
    s0 = app.speed
    key(app, pygame.K_RIGHT)
    assert app.speed > s0
    sc = app.sim.scenario
    key(app, pygame.K_s)
    assert app.sim.scenario != sc
    key(app, pygame.K_SPACE)
    key(app, pygame.K_SPACE)
    assert not app.running and app.status[0] == "PAUSED"
    key(app, pygame.K_r)
    assert app.sim.time == 0 and app.status[0] == "READY"
    key(app, pygame.K_m)
    assert isinstance(app.sim.controller, FixedTimeController)
    key(app, pygame.K_m)
    assert isinstance(app.sim.controller, TableDrivenAgent)


def test_overlays_render(app):
    for k in (pygame.K_h, pygame.K_t):
        key(app, k)
        app.draw()
        key(app, pygame.K_ESCAPE)
        assert app.overlay is None


def test_buttons_are_clickable(app):
    start = app.buttons[0]
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=start.rect.center))
    assert app.running
