"""Standalone synthetic diagnostic of picking the best UTC time from 96.
Needs NumPy. No external inputs. No real prices, no inference about BTC.
Each candidate trades one specific quarter-hour per day. Its comparison
trades 5 min later. Both hold for 1 min. Returns and fees are in basis points
of requested size. Under this toy null all expected gross returns are zero.
"""
import numpy as np

SEED = 26122027
WORLDS, DAYS, SLOTS, BATCH = 2000, 90, 96, 100
FEE = 24.0  # flat illustrative round-trip cost for both arms
SD = 20.0   # conditional gross noise scale, bp
PHI = 0.80  # persistent daily log-volatility state
SCATTER = 0.35
ALPHA = 0.05

def simulate(generator, effect=0.0):
    # Stationary Gaussian log-volatility, shared across both legs and all slots.
    # No predictable sign. Ignore actual order books, capital constraints and gaps.
    scores, profits = [], []
    for _ in range(WORLDS // BATCH):
        x = generator.standard_normal((BATCH, DAYS))
        for d in range(1, DAYS):
            x[:,d] = PHI*x[:,d-1] + np.sqrt(1-PHI**2)*x[:,d]
        scale = SD*np.exp(SCATTER*x - SCATTER**2/2)[:,:,None]
        a = generator.standard_normal((BATCH, DAYS, SLOTS))*scale - FEE + effect
        b = generator.standard_normal((BATCH, DAYS, SLOTS))*scale - FEE
        scores.append((a-b).mean(axis=1))
        profits.append(a.mean(axis=1))
    return np.vstack(scores), np.vstack(profits)

def main():
    if WORLDS % BATCH:
        raise ValueError('Choose a batch size that divides the number of worlds')
    seeds = np.random.SeedSequence(SEED).spawn(3)
    streams = [np.random.Generator(np.random.PCG64(s)) for s in seeds]
    cal,_ = simulate(streams[0])
    # For B calibration trials and upper-tail count k, p=(k+1)/(B+1).
    # Scores have a continuous distribution. A strict comparison to this
    # order statistic implements p <= 0.05 for B=2000.
    idx = WORLDS - int(ALPHA*(WORLDS+1))
    threshold_one = np.sort(cal[:,0])[idx]
    threshold_best = np.sort(cal.max(axis=1))[idx]
    score, pnl = simulate(streams[1])
    test, pnl_test = simulate(streams[2])
    rows = np.arange(WORLDS)
    winner = score.argmax(axis=1)
    selected = score[rows,winner]
    frozen = test[rows,winner]
    print('Synthetic only. NumPy',np.__version__, 'seed',SEED, 'histories per group', WORLDS)
    print(f'Single / best-of-96 5% reference cutoffs in paired bp: {threshold_one:.4f} / {threshold_best:.4f}')
    def report(label, flags):
        print(f'{label}: {int(flags.sum())}/{WORLDS} ({100*flags.mean():.2f}%)')
    report('Fixed slot vs single cutoff',score[:,0]>threshold_one)
    report('Selected slot vs single cutoff on selection days', selected>threshold_one)
    report('Selected slot vs best-of-96 cutoff on selection days',selected>threshold_best)
    report('Frozen selection vs single cutoff on new independent days',frozen>threshold_one)
    report('Selected slot positive absolute net on selection days',pnl[rows,winner]>0)
    print(f'Mean relative score, selection / new days (bp): {selected.mean():.4f} / {frozen.mean():.4f}')
    print(f'Mean absolute net, selection / new days (bp): {pnl[rows,winner].mean():.4f} / {pnl_test[rows,winner].mean():.4f}')
    # A deterministic location shift to verify sign and sensitivity, no new trials.
    report('Positive control, fixed slot with +50bp gross shift clears relative cutoff and net >0',
           (score[:,0]+50>threshold_one)&(pnl[:,0]+50>0))
if __name__ == '__main__':
    main()
