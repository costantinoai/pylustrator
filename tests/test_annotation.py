"""An annotation must move by the drag, once.

`ax.annotate(..., textcoords="offset points")` -- which is also what
`ax.bar_label` produces -- keeps its anchor in data coordinates and its position
as an offset from that anchor. The two were treated as one coordinate system, so
the anchor was set from an offset in points: dragging such a label moved it far
outside the axes, where it was clipped and appeared to vanish.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest

import matplotlib.pyplot as plt
from matplotlib.backend_bases import MouseEvent
from matplotlib.text import OffsetFrom

from base_test_class import BaseTest


def offset_points(axes):
    return dict(xytext=(0, 6), textcoords="offset points")


# The ways `annotate` can be told where the text goes, and one where the anchor
# is measured from an artist. The first four place the text relative to the
# anchor, on both axes or on one; the others do not. A drag has to move the
# text by the drag in every one of them.
ANNOTATIONS = {
    "offset points": offset_points,
    "offset pixels": lambda axes: dict(xytext=(0, 8), textcoords="offset pixels"),
    "offset fontsize": lambda axes: dict(xytext=(0, 0.6), textcoords="offset fontsize"),
    "offset on one axis": lambda axes: dict(
        xytext=(0.2, 6), textcoords=("data", "offset points")
    ),
    "data": lambda axes: dict(xytext=(0.2, 12)),
    "axes fraction": lambda axes: dict(xytext=(0.3, 0.6), textcoords="axes fraction"),
    "a transform": lambda axes: dict(
        xytext=(0.2, 12), xycoords=axes.transData, textcoords=axes.transData
    ),
    "an offset from an artist": lambda axes: dict(
        xytext=(0, 6), textcoords=OffsetFrom(axes.patches[0], (0.5, 1.0))
    ),
    "an anchor measured from an artist": lambda axes: dict(
        xy=(0, 4), xycoords=OffsetFrom(axes.patches[0], (0.5, 1.0)), **offset_points(axes)
    ),
}

def note(axes, x, height, text):
    """an annotation above a bar"""
    return axes.annotate(text, (x, height), ha="center", **offset_points(axes))


def label(axes, x, height, text):
    """a plain text above a bar"""
    return axes.text(x, height + 1, text, ha="center")


def mouse(fig, name, x, y):
    """send the canvas a mouse event, the way the window does"""
    fig.canvas.callbacks.process(name, MouseEvent(name, fig.canvas, x, y, button=1))


# A script with one annotation, to be saved and run again.
SCRIPT = """
import matplotlib.pyplot as plt
import pylustrator

pylustrator.start()
fig = plt.figure(1, figsize=(5, 3))
plt.clf()
axes = fig.add_subplot()
axes.bar([0, 1], [10, 20])
axes.annotate("***", (0, 10), xytext=(0, 6), textcoords="offset points", ha="center")
plt.show(hide_window=True)
"""


class TestAnnotation(BaseTest):
    def _figure(self, annotation=offset_points, texts=None):
        import pylustrator
        from pylustrator import QtGuiDrag

        pylustrator.start()
        fig = plt.figure(figsize=(5, 3))
        axes = fig.subfigures(1, 1).add_subplot()
        axes.bar([0, 1], [10, 20])
        axes.set_ylim(0, 25)
        if texts is None:
            axes.annotate("***", **{"xy": (0, 10), "ha": "center", **annotation(axes)})
        else:
            texts(axes)
        fig.canvas.draw()
        QtGuiDrag.pyl_show(hide_window=True)
        fig.canvas.draw()
        self.fig = fig
        return fig, axes

    @staticmethod
    def _corner(artist):
        box = artist.get_window_extent()
        return box.x0, box.y0

    @staticmethod
    def _centre(artist):
        box = artist.get_window_extent()
        return (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2

    @staticmethod
    def _place(text):
        """the point a text is placed at, on the canvas"""
        return text.get_transform().transform(text.get_position())

    def test_dragging_an_annotation_moves_it_by_the_drag(self):
        fig, axes = self._figure()
        note = [text for text in axes.texts if text.get_text() == "***"][0]
        before = self._corner(note)

        self.move_element((20, 20), note)
        fig.canvas.draw()

        after = self._corner(note)
        self.assertAlmostEqual(after[0] - before[0], 20, places=3)
        self.assertAlmostEqual(after[1] - before[1], 20, places=3)

        # A drag reports the same target points on every motion event, so
        # setting them repeatedly must not walk the annotation across the axes.
        for _ in range(3):
            self.move_element((0, 0))
        fig.canvas.draw()
        self.assertAlmostEqual(self._corner(note)[0], after[0], places=3)
        self.assertAlmostEqual(self._corner(note)[1], after[1], places=3)
        # The offset from the anchor is what the editor writes, so the anchor
        # and the offset must both be recorded for the move to be reproducible.
        changes = "\n".join(fig.change_tracker.sorted_changes())
        self.assertIn("position=", changes)
        self.assertIn(".xy = ", changes)
        plt.close(fig)

    def test_every_way_of_placing_the_text_moves_by_the_drag(self):
        for name, annotation in ANNOTATIONS.items():
            with self.subTest(annotation=name):
                fig, axes = self._figure(annotation)
                note = axes.texts[0]
                before = self._corner(note)

                # the second call is what a further motion event does: it sets
                # the points the first one has already set
                self.move_element((20, 20), note)
                self.move_element((0, 0))
                fig.canvas.draw()

                after = self._corner(note)
                self.assertAlmostEqual(after[0] - before[0], 20, places=3, msg=name)
                self.assertAlmostEqual(after[1] - before[1], 20, places=3, msg=name)
                plt.close(fig)

    def _edit_font_size(self, note, size):
        """what the property panel does when a value is edited"""
        note.set_fontsize(size)
        self.fig.change_tracker.addNewTextChange(note)

    def test_saving_a_text_property_keeps_the_moved_anchor(self):
        fig, axes = self._figure()
        note = axes.texts[0]
        self.move_element((20, 20), note)

        # Describing the text anew replaces what was recorded for it. The anchor
        # is not part of that description, and the offset is measured from it.
        self._edit_font_size(note, 14)

        changes = "\n".join(fig.change_tracker.sorted_changes())
        self.assertIn("fontsize=14", changes)
        self.assertIn(".xy = ", changes)
        plt.close(fig)

    def test_undoing_a_deletion_keeps_the_moved_anchor(self):
        fig, axes = self._figure()
        note = axes.texts[0]
        self.move_element((20, 20), note)

        # Deleting drops what is recorded for the text, and undoing describes
        # the text anew: the anchor has to come through both. It is not written
        # while the annotation is deleted, because a line for a text that is not
        # there addresses whichever text has its index when the code runs again.
        fig.change_tracker.removeElement(note)
        self.assertNotIn(".xy = ", "\n".join(fig.change_tracker.sorted_changes()))
        fig.change_tracker.backEdit()
        self.assertIn(".xy = ", "\n".join(fig.change_tracker.sorted_changes()))
        plt.close(fig)

    def test_a_text_snaps_to_where_another_one_is_drawn(self):
        # Annotations store an offset from their anchor and plain texts a place
        # in the data, so the snap can only compare where each one is drawn.
        for first, second in ((note, note), (label, label), (note, label), (label, note)):
            pair = f"{first.__name__} onto {second.__name__}"
            with self.subTest(pair=pair):
                fig, axes = self._figure(
                    texts=lambda axes: (
                        first(axes, 0, 10, "***"),
                        second(axes, 1, 20, "n.s."),
                    )
                )
                dragged, other = axes.texts
                x, y = self._centre(dragged)
                gap = self._centre(other)[0] - x

                # drag with the mouse and let go a few pixels short of the
                # other one's x: the snap has to pull the text the rest of the way
                mouse(fig, "button_press_event", x, y)
                for dx in (gap / 2, gap - 4):
                    mouse(fig, "motion_notify_event", x + dx, y)
                mouse(fig, "button_release_event", x + gap - 4, y)
                fig.canvas.draw()

                self.assertAlmostEqual(
                    self._centre(dragged)[0], self._centre(other)[0], places=3, msg=pair
                )
                plt.close(fig)

    def test_an_axis_label_snaps_to_the_height_of_another_text(self):
        def texts(axes):
            # a text beside the x label, 14 pixels below the label's own height
            axes.set_xlabel("x")
            other = axes.text(0.95, 0, "note", va="top", transform=axes.transAxes)
            plt.gcf().canvas.draw()
            x, height = self._place(other)[0], self._place(axes.xaxis.label)[1] - 14
            other.set_position(axes.transAxes.inverted().transform((x, height)))

        fig, axes = self._figure(texts=texts)
        label, other = axes.xaxis.label, axes.texts[0]
        x, y = self._centre(label)

        # The same snap serves every text, and a label is the one whose place
        # changes under it: the snap has to see the label where the drag has
        # brought it, not where it was when the mouse went down.
        mouse(fig, "button_press_event", x, y)
        for dy in (-4, -7, -10):
            mouse(fig, "motion_notify_event", x, y + dy)
        mouse(fig, "button_release_event", x, y - 10)
        fig.canvas.draw()

        self.assertAlmostEqual(self._place(label)[1], self._place(other)[1], places=3)
        plt.close(fig)

    def _run_script(self):
        fig, _ = self.run_plot_script()
        fig.canvas.draw()
        return fig, fig.axes[0].texts[0]

    def _save_and_close(self, fig):
        fig.change_tracker.save()
        plt.close(fig)

    def test_the_saved_code_puts_the_annotation_where_it_was_left(self):
        self.filename.write_text(SCRIPT)

        fig, note = self._run_script()
        self.move_element((20, 20), note)
        fig.canvas.draw()
        dragged, anchor = self._corner(note), note.xy
        self._save_and_close(fig)

        # run again: the generated code alone has to reproduce the drag
        fig, note = self._run_script()
        self.assertAlmostEqual(self._corner(note)[0], dragged[0], places=2)
        self.assertAlmostEqual(self._corner(note)[1], dragged[1], places=2)

        # and it has to do so after the text is edited in this later session
        self._edit_font_size(note, 14)
        fig.canvas.draw()
        edited = self._corner(note)
        self._save_and_close(fig)

        fig, note = self._run_script()
        self.assertAlmostEqual(note.xy[0], anchor[0], places=5)
        self.assertAlmostEqual(note.xy[1], anchor[1], places=5)
        self.assertAlmostEqual(self._corner(note)[0], edited[0], places=2)
        self.assertAlmostEqual(self._corner(note)[1], edited[1], places=2)

        # a second drag replaces the saved anchor instead of adding another
        self.move_element((5, 5), note)
        self._save_and_close(fig)
        saved = self.filename.read_text()
        self.assertEqual(saved.count(".texts[0].xy = "), 1)

    def test_the_selection_sits_on_the_text_and_does_not_scale(self):
        fig, axes = self._figure()
        note = [text for text in axes.texts if text.get_text() == "***"][0]
        fig.figure_dragger.select_element(note)
        selection, box = fig.selection, note.get_window_extent()

        # A rectangle around every point of an annotation reaches back to its
        # anchor, so it does not sit on the text and it changes shape as the
        # text is dragged. And no text scales with its rectangle: the corners
        # would move the position and the anchor apart without changing the
        # type size, which the font controls own.
        self.assertAlmostEqual(selection.width(), box.width, places=3)
        self.assertAlmostEqual(selection.height(), box.height, places=3)
        self.assertFalse(selection.do_target_scale())

        self.move_element((25, -18))
        fig.canvas.draw()
        moved = note.get_window_extent()
        self.assertAlmostEqual(fig.selection.width(), moved.width, places=3)
        self.assertAlmostEqual(fig.selection.height(), moved.height, places=3)
        plt.close(fig)


if __name__ == "__main__":
    unittest.main()
