BUILTINS={
    'Editing':'Inspect project_context first. Review track locks, gaps and frame rate. Describe intended cuts in frames and submit small reversible batches. Inspect changed ranges.',
    'Cinematic':'Compare motion-sensitive sheets with fast overviews. Preserve screen direction and shot continuity. Preview fades on overlapping tracks before applying a grade.',
    'YouTube':'Inspect the hook, speech pacing and gaps. Keep evidence and setup near each payoff. Avoid cuts that change the speaker’s meaning.',
    'Short form':'Choose one complete idea. Check its hook and ending against transcript and source. Flag any framing that needs a manual portrait crop.',
    'Documentary':'Preserve chronology and attribution. Keep interview context and note uncertain time ranges. Avoid implying facts through unrelated B-roll.',
    'Audio engineering':'Inspect mixed peaks, quiet ranges and linked audio. Use gain keys conservatively. A sampled peak is not a loudness measurement.',
    'Color':'Check representative images before grading. Use grade_clips on a small group. Compare the result against the original and inspect the RGB parade.',
    'Captions':'Require verified timestamps and transcript. Keep clauses intact and check speaker names. Do not infer speech from stills. Report absent caption capabilities.',
    'Motion graphics':'Plan entrances in frames. Animate scale or opacity with two keys and check first, middle and last frames. Prefer a separate upper track.',
    'Context economy':'Start with project_context, reuse revisions, analyze only the relevant frame range and request a sheet only for unresolved visual questions.',
    'Plugin development':'Use the declarative grade manifest api 1. Validate ranges, preserve neutral defaults and test undo. Never run code from imported presets.',
    'Quality inspection':'Check missing files and video gaps. Investigate possible cuts, quiet and dark samples with narrow follow-up requests. Report blind spots and avoid automatic removal.'
}
def validate_skills(data):
    if not isinstance(data,dict) or len(data)>50:raise ValueError('Expected at most 50 skills')
    for name,entry in data.items():
        if not isinstance(name,str) or not 1<=len(name)<=70 or not isinstance(entry,dict) or not isinstance(entry.get('text'),str) or not 1<=len(entry['text'])<=6000 or type(entry.get('enabled'))!=bool:
            raise ValueError('Invalid instruction or name')

def entries(p):
    return {k:dict(text=v,enabled=True) for k,v in BUILTINS.items()}|p.get('skills',{})

