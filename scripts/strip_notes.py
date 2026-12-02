"""Copy a deck without its speaker notes (for the published .pptx).

    python scripts/strip_notes.py in.pptx out.pptx

Drops every slide's notes page; slides, animations and hidden slides are untouched. Needs python-pptx.
"""
import sys

from pptx import Presentation


def main(src, out):
    prs = Presentation(src)
    n = 0
    for s in prs.slides:
        for rid, rel in list(s.part.rels.items()):
            if rel.reltype.endswith('/notesSlide'):
                s.part.drop_rel(rid)
                n += 1
    prs.save(out)
    left = sum(1 for s in Presentation(out).slides if s.has_notes_slide)
    print(f'removed {n} notes pages; {left} left')


if __name__ == '__main__':
    main(*sys.argv[1:3])
