"""Expand a deck's click builds into separate slides, for a PDF that shows every step.

    python scripts/expand_builds.py in.pptx out.pptx

For every visible slide up to (not including) the "Backup" divider:
  - no click animations -> one copy, page number unchanged ("14");
  - N clicks            -> N+1 copies, page numbers "14.1" ... "14.(N+1)"; copy k shows the static shapes plus
                           everything that enters on clicks 1..k-1 (exit effects are honoured too).
Paragraph builds (a text box revealed bullet by bullet) keep their layout: not-yet-revealed paragraphs are made
fully transparent instead of removed. Hidden slides and the backups are dropped. Needs python-pptx.
"""
import copy
import sys

from lxml import etree
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Inches

P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
SHAPE_TAGS = {qn('p:sp'), qn('p:pic'), qn('p:grpSp'), qn('p:graphicFrame'), qn('p:cxnSp')}


def text_of(slide):
    return [sh.text_frame.text.strip() for sh in slide.shapes if sh.has_text_frame]


def clicks(slide):
    """List of clicks; each click is a list of (class, spid, (st, end) | None)."""
    tm = slide._element.find(qn('p:timing'))
    if tm is None:
        return []
    seq = next((c for c in tm.iter(f'{{{P}}}cTn') if c.get('nodeType') == 'mainSeq'), None)
    if seq is None:
        return []
    out = []
    for par in seq.find(f'{{{P}}}childTnLst'):
        effects = []
        for ctn in par.iter(f'{{{P}}}cTn'):
            cls = ctn.get('presetClass')
            if not cls:
                continue
            for tgt in ctn.iter(f'{{{P}}}spTgt'):
                rg = tgt.find(f'{{{P}}}txEl/{{{P}}}pRg')
                effects.append((cls, tgt.get('spid'), (int(rg.get('st')), int(rg.get('end'))) if rg is not None else None))
                break
        out.append(effects)
    return out


def duplicate(prs, src):
    """Append a copy of slide `src` (shapes, background, relationships); returns the new slide."""
    dst = prs.slides.add_slide(src.slide_layout)
    dcs, scs = dst._element.find(qn('p:cSld')), src._element.find(qn('p:cSld'))
    tree = dcs.find(qn('p:spTree'))
    for el in list(tree):
        if el.tag in SHAPE_TAGS:
            tree.remove(el)
    if scs.find(qn('p:bg')) is not None:
        dcs.insert(0, copy.deepcopy(scs.find(qn('p:bg'))))
    for el in scs.find(qn('p:spTree')):
        if el.tag in SHAPE_TAGS:
            tree.append(copy.deepcopy(el))
    rmap = {}
    for rid, rel in src.part.rels.items():
        if rel.reltype.endswith('/slideLayout') or rel.reltype.endswith('/notesSlide'):
            continue
        if rel.is_external:
            rmap[rid] = dst.part.relate_to(rel.target_ref, rel.reltype, is_external=True)
        else:
            rmap[rid] = dst.part.relate_to(rel.target_part, rel.reltype)
    for el in tree.iter():
        for att in list(el.attrib):
            if att.startswith(f'{{{R}}}') and el.get(att) in rmap:
                el.set(att, rmap[el.get(att)])
    return dst


def by_id(slide):
    out = {}
    for c in slide.shapes._spTree.iter(qn('p:cNvPr')):
        sh = c.getparent().getparent()
        if sh.tag in SHAPE_TAGS:
            out[c.get('id')] = sh
    return out


def hide_paragraphs(sh_el, st, end):
    paras = list(sh_el.iter(qn('a:p')))
    for p in paras[st:end + 1]:
        for r in p.iter(qn('a:r')):
            rpr = r.find(qn('a:rPr'))
            if rpr is None:
                rpr = etree.SubElement(r, qn('a:rPr')); r.remove(rpr); r.insert(0, rpr)
            for tag in ('a:solidFill', 'a:gradFill', 'a:noFill'):
                for f in rpr.findall(qn(tag)):
                    rpr.remove(f)
            fill = etree.Element(qn('a:solidFill'))
            clr = etree.SubElement(fill, qn('a:srgbClr')); clr.set('val', 'FFFFFF')
            etree.SubElement(clr, qn('a:alpha')).set('val', '0')
            ln = rpr.find(qn('a:ln'))
            (ln.addnext(fill) if ln is not None else rpr.insert(0, fill))
        ppr = p.find(qn('a:pPr'))
        if ppr is not None:
            for b in ppr.findall(qn('a:buChar')) + ppr.findall(qn('a:buAutoNum')):
                ppr.remove(b)
            etree.SubElement(ppr, qn('a:buNone'))


def set_number(slide, label):
    for sh in slide.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip().isdigit() and sh.top > Inches(6.9) and sh.left > Inches(11.5):
            runs = sh.text_frame.paragraphs[0].runs
            runs[0].text = label
            for r in runs[1:]:
                r.text = ''


def main(src_path, out_path):
    prs = Presentation(src_path)
    originals = list(prs.slides)
    keep = []
    for s in originals:
        if 'Backup' in text_of(s):
            break
        if s._element.get('show') != '0':
            keep.append(s)
    pages = 0
    for n, s in enumerate(originals, 1):
        if s not in keep:
            continue
        cl = clicks(s)
        if not cl:
            d = duplicate(prs, s); pages += 1
            continue
        for k in range(len(cl) + 1):          # k clicks already done
            d = duplicate(prs, s)
            ids = by_id(d)
            for i, effects in enumerate(cl):
                for cls, spid, rg in effects:
                    el = ids.get(spid)
                    if el is None or el.getparent() is None:
                        continue
                    if cls == 'entr' and i >= k:
                        if rg is None:
                            el.getparent().remove(el)
                        else:
                            hide_paragraphs(el, *rg)
                    elif cls == 'exit' and i < k and rg is None:
                        el.getparent().remove(el)
            set_number(d, f'{n}.{k + 1}')
            pages += 1
    # keep only the expanded copies
    lst = prs.slides._sldIdLst
    for el in list(lst)[:len(originals)]:
        rid = el.get(f'{{{R}}}id')
        lst.remove(el)
        prs.part.drop_rel(rid)
    prs.save(out_path)
    print(f'{len(keep)} visible slides -> {pages} pages')


if __name__ == '__main__':
    main(*sys.argv[1:3])
