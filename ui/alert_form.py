"""The session-alert form: the one place Gnomon asks for typing.

The clock tile cannot take keyboard focus (that is the point of it), so the
end time is entered in a small standard alert instead. Opening it makes
Gnomon the active app for as long as it is up; when it closes, whichever
app was in front before — Meet, in practice — is brought back.
"""

from __future__ import annotations

import os
from datetime import datetime

from AppKit import (
    NSAlert,
    NSAlertFirstButtonReturn,
    NSAlertThirdButtonReturn,
    NSApplication,
    NSDatePicker,
    NSDatePickerElementFlagHourMinute,
    NSDatePickerStyleTextFieldAndStepper,
    NSPopUpButton,
    NSStatusWindowLevel,
    NSTextAlignmentRight,
    NSTextField,
    NSView,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWorkspace,
)
from Foundation import NSDate, NSMakeRect

from core import alarm, clockface

WARN_TITLES = ["No warning", "1 minute before"] + [
    f"{minutes} minutes before" for minutes in range(2, alarm.MAX_WARN_MINUTES + 1)
]

SET = "set"
OFF = "off"


def build_form(end: float, warn_minutes: int):
    """(container view, time picker, warning pop-up), filled with defaults."""
    form = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, 292, 62))

    def label(text, y):
        field = NSTextField.labelWithString_(text)
        field.setAlignment_(NSTextAlignmentRight)
        field.setFrame_(NSMakeRect(0, y, 108, 20))
        form.addSubview_(field)

    label("Session ends at", 37)
    picker = NSDatePicker.alloc().initWithFrame_(NSMakeRect(116, 34, 120, 26))
    picker.setDatePickerStyle_(NSDatePickerStyleTextFieldAndStepper)
    picker.setDatePickerElements_(NSDatePickerElementFlagHourMinute)
    picker.setDateValue_(NSDate.dateWithTimeIntervalSince1970_(end))
    picker.sizeToFit()
    form.addSubview_(picker)

    label("Warning", 5)
    popup = NSPopUpButton.alloc().initWithFrame_pullsDown_(NSMakeRect(113, 0, 179, 26), False)
    popup.addItemsWithTitles_(WARN_TITLES)
    popup.selectItemAtIndex_(alarm.clamp_warn(warn_minutes))
    form.addSubview_(popup)
    return form, picker, popup


def read_form(picker, popup) -> tuple[int, int, int]:
    """(hour, minute, warning minutes) as currently shown in the form."""
    chosen = datetime.fromtimestamp(picker.dateValue().timeIntervalSince1970())
    return chosen.hour, chosen.minute, int(popup.indexOfSelectedItem())


def build_alert(end: float, warn_minutes: int, armed: bool, note: str | None = None):
    """(alert, time picker, warning pop-up), ready to run.

    `note` replaces the usual explanation when the form is being shown a
    second time because the first answer could not be used.
    """
    form, picker, popup = build_form(end, warn_minutes)

    alert = NSAlert.alloc().init()
    alert.setMessageText_("Session alert")
    alert.setInformativeText_(
        note
        or "The clock flashes at the warning and again when the session ends. "
        "Click the clock to stop the flashing."
    )
    alert.addButtonWithTitle_("Set")      # Return
    alert.addButtonWithTitle_("Cancel")   # Esc
    if armed:
        alert.addButtonWithTitle_("Turn Off")
    alert.setAccessoryView_(form)
    window = alert.window()
    window.setInitialFirstResponder_(picker)
    # Same reach as the tile itself, so the form also appears over a
    # full-screen call instead of on some other Space.
    window.setLevel_(NSStatusWindowLevel)
    window.setCollectionBehavior_(
        NSWindowCollectionBehaviorCanJoinAllSpaces
        | NSWindowCollectionBehaviorFullScreenAuxiliary
    )
    return alert, picker, popup


def app_in_front():
    """The app the person is working in (Meet, in practice), or None if that
    is Gnomon itself."""
    front = NSWorkspace.sharedWorkspace().frontmostApplication()
    if front is None or front.processIdentifier() == os.getpid():
        return None
    return front


def hand_back_to(app) -> None:
    """Return keyboard focus to `app`, as given by app_in_front()."""
    if app is not None:
        app.activateWithOptions_(0)


def run_in_front(alert, hand_back: bool = True, near=None):
    """Run `alert` as the frontmost thing on screen and return its answer.

    Gnomon is normally never the active app, so it has to step forward to be
    typed into or clicked through, and step back afterwards: whichever app
    was in front before (Meet, in practice) is brought back. The alert gets
    the tile's own reach, so it also appears over a full-screen call instead
    of on some other Space.

    `hand_back=False` leaves the stepping back to the caller. The session
    alert needs that, because its form can come up twice in a row: macOS
    changes the front app a moment AFTER it is asked to, so the second form
    would find Gnomon still in front, and Meet would never be given back.

    `near` is (the tile's frame, the visible frame of its screen): the alert
    opens beside the tile. Left to itself it opens in the middle of the
    screen, which in a full-screen call is the client's face.
    """
    window = alert.window()
    window.setLevel_(NSStatusWindowLevel)
    window.setCollectionBehavior_(
        NSWindowCollectionBehaviorCanJoinAllSpaces
        | NSWindowCollectionBehaviorFullScreenAuxiliary
    )
    app = NSApplication.sharedApplication()
    previous = app_in_front() if hand_back else None
    app.activateIgnoringOtherApps_(True)
    if near is not None:
        # runModal centres a window that is not on screen yet and leaves one
        # that is where it stands, so it is placed and shown first.
        alert.layout()
        size = window.frame().size
        window.setFrameOrigin_(clockface.beside_origin(*near, (size.width, size.height)))
        window.orderFrontRegardless()
    try:
        return alert.runModal()
    finally:
        hand_back_to(previous)


def ask(end: float, warn_minutes: int, armed: bool, note: str | None = None, near=None):
    """Show the form and wait for an answer.

    Returns (SET, hour, minute, warn_minutes), (OFF,) or None for Cancel.
    The clock keeps ticking behind it: its timer runs in the common run-loop
    modes, which include the modal one. Focus is NOT handed back here; the
    caller does that once it has its answer (see run_in_front).
    """
    alert, picker, popup = build_alert(end, warn_minutes, armed, note)

    response = run_in_front(alert, hand_back=False, near=near)
    if response == NSAlertFirstButtonReturn:
        return (SET, *read_form(picker, popup))
    if armed and response == NSAlertThirdButtonReturn:
        return (OFF,)
    return None
