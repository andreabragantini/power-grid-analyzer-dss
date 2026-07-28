from .time_analysis import run as run_time
from .spatial_analysis import run as run_spatial
from .loss_analysis import run as run_losses
from .ranking import run as run_ranking


def run_all(ctx):
    """Run all post-processing analyses in order."""
    print("\n--- Time analysis ---")
    run_time(ctx)

    print("\n--- Spatial analysis ---")
    run_spatial(ctx)

    print("\n--- Loss analysis ---")
    run_losses(ctx)

    print("\n--- Rankings ---")
    run_ranking(ctx)

    print(f"\nPost-processing complete. Results in: {ctx.results_dir}")
