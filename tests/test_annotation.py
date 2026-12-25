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

class TestAnnotation(BaseTest):
    def _figure(self, annotation=offset_points):
        import pylustrator
        from pylustrator import QtGuiDrag

        pylustrator.start()
        fig = plt.figure(figsize=(5, 3))
        axes = fig.subfigures(1, 1).add_subplot()
        axes.bar([0, 1], [10, 20])
        axes.annotate("***", **{"xy": (0, 10), "ha": "center", **annotation(axes)})
        fig.canvas.draw()
        QtGuiDrag.pyl_show(hide_window=True)
        fig.canvas.draw()
        self.fig = fig
        return fig, axes

    @staticmethod
    def _corner(artist):
        box = artist.get_window_extent()
        return box.x0, box.y0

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
