import bidi


def get_style(run, para=None, resolver=None):
    # resolver (format_classifier.StyleResolver): bold as Word shows Hebrew text, by bCs through the style chain.
    # run.bold reads w:b, which Word ignores for Hebrew: until Nov 2026 it printed 53 footnote runs bold that
    # Word shows regular, and 6 the other way round.
    bold = resolver.resolve(run, para, "bold") if resolver is not None else run.bold
    return 'bolded' if bold else 'normal'


def analyze_footnote(note, resolver=None, directions=None):
    # directions (bidi.Directions): a stretch Word prints left to right gets bidi.py's marks
    result = []

    for i, para in enumerate(note.paragraphs):
        runs = para.runs
        texts = bidi.isolate_paragraph(directions, para, runs) if directions else [r.text for r in runs]
        for run, text in zip(runs, texts):
            result.append({
                'text': text,
                'style': "sub-subject_small" if get_style(run, para, resolver) == 'bolded' else "definition_small"
            })
        if result[-1]['style'] != 'new_line':
            # dont add at the end ; dont add two consecutive new_lines
            result.append({'text': '\n', 'style': 'new_line'})

    while result and result[-1]['style'] == 'new_line':
        result.pop()

    return result
