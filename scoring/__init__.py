"""LOFT scoring, built into the site so it can score pushed runs by itself.

calculate_metrics.py and answer_extraction.py are copied unchanged from skylight-org/agentic-longcontext,
benchmark/loft/ on master at b551632 (Apache-2.0, see their headers; calculate_metrics.py follows LOFT's own
evaluation, google-deepmind/loft). score_frame() does what that repo's runner does before scoring
(benchmark/results.py, score_prediction_frame), so each task's average equals the run's metrics.json.
Needs numpy, pandas and scipy (requirements.txt).
"""


def score_frame(frame):
    """LOFT metrics of a prediction frame (columns: task, answers, predicted_answer, answer_prefix)."""
    from .calculate_metrics import calculate_metrics

    frame = frame.copy()
    frame["predicted_answer"] = frame["predicted_answer"].fillna("").astype(str)
    return calculate_metrics(frame)
