import numpy as np
from scipy import stats

def check_significance(control_data, test_data, metric="replied"):
    """
    Perform a statistical test (Mann-Whitney U) on the dataset.
    Returns the p-value and lift.
    control_data: list of 1s and 0s (replied or not)
    test_data: list of 1s and 0s
    """
    # Si on n'a pas assez de données
    if len(control_data) < 5 or len(test_data) < 5:
        return {"p_value": 1.0, "lift": 0.0, "winner": "insufficient_data"}
        
    c_mean = np.mean(control_data)
    t_mean = np.mean(test_data)
    
    # Éviter la division par zéro
    if c_mean == 0:
        if t_mean > 0:
            lift = 100.0  # +100% (arbitrary max for 0 baseline)
        else:
            lift = 0.0
    else:
        lift = ((t_mean - c_mean) / c_mean) * 100

    # Mann-Whitney U test
    # scipy.stats.mannwhitneyu returns (statistic, pvalue)
    # alternative='two-sided' checks if distributions are different
    stat, p_value = stats.mannwhitneyu(test_data, control_data, alternative='two-sided')
    
    # We define a standard alpha of 0.05
    if p_value < 0.05:
        winner = "test" if t_mean > c_mean else "control"
    else:
        winner = "inconclusive"
        
    return {
        "control_mean": round(c_mean * 100, 2),
        "test_mean": round(t_mean * 100, 2),
        "lift": round(lift, 2),
        "p_value": round(p_value, 4),
        "winner": winner
    }
