from pysx import Fragment, on_event, pysx, signal

from .components import (
    Action,
    Actions,
    Description,
    Eyebrow,
    Metric,
    Page,
    Title,
    Value,
    example_app,
    example_title,
)


def app() -> Fragment:
    example_title("Counter")

    # Created per session. A module-scope signal would be shared by every
    # connected client.
    count = signal(0)

    # The id of the control that last reported an event, read from the snapshot.
    source = signal("none")

    def increment(_e: object) -> None:
        count.set(count() + 1)

    return pysx(t"""
        Page(id="container"):
            header:
                Eyebrow: "pysx / examples"
                Title: "Counter"
                Description: "A simple counter. Each click adds one to the total."
            Metric:
                "Count: "
                Value: {count}
            Actions:
                Action(type="button", onClick={increment}): "Increment"
                Action(
                    id="reset" type="button"
                    onClick={(lambda _event: count.set(0))}
                ): "Reset"
                Action(
                    id="report" type="button"
                    onClick={on_event(lambda event: source.set(event.target))}
                ): "Report source"
            Metric:
                "Last source: "
                Value(id="source"): {source}
    """)


example = example_app(app)
