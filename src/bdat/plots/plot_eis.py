import typing
from datetime import timezone

import numpy as np
import pandas as pd
import pytz

import altair as alt
from bdat import entities
from bdat.database.storage.entity import Entity
from bdat.database.storage.storage import Storage
from bdat.entities.patterns import EISEval
from bdat.entities.plots import Plotdata
from bdat.plots.plot import plot

from .plot_steps import plot_steps


@plot("eis")
def plot_eis(
    storage: Storage,
    testeval: Entity,
    df: pd.DataFrame | None = None,
) -> Plotdata:
    if not isinstance(testeval, entities.patterns.TestEval):
        raise Exception("Invalid resource type")

    eis = None
    for e in testeval.evals:
        if isinstance(e, EISEval):
            eis = e
            break
    if eis is None:
        raise Exception("No EIS eval found")

    eisDf = pd.DataFrame(
        {
            "batteryVoltage": eis.batteryVoltage,
            "frequency": eis.frequency,
            "real": eis.real,
            "imaginary": eis.imaginary,
            "amplitude": eis.amplitude,
            "phase": eis.phase,
            "excitationAmplitude": eis.excitationAmplitude,
            "soc": eis.soc,
            "capacity": eis.capacity,
            "temperature": eis.temperature,
        }
    )
    eisDf = eisDf[eisDf.imaginary <= 0]

    xRange = [min(eisDf.real), max(eisDf.real)]
    yRange = [min(eisDf.imaginary), max(eisDf.imaginary)]
    xScale = xRange[1] - xRange[0]
    yScale = yRange[1] - yRange[0]
    scale = max(xScale, yScale) * 1.1
    xRange = [(sum(xRange) - scale) / 2, (sum(xRange) + scale) / 2]
    yRange = [(sum(yRange) + scale) / 2, (sum(yRange) - scale) / 2]

    starttime = eis.starttime.astimezone(pytz.timezone("Europe/Berlin"))
    chart = (
        alt.Chart(
            eisDf,
            title=f"{testeval.test.object.title} - {eis.temperature:.2f} °C, {eis.soc:.2f}% SOC ({starttime.strftime('%d.%m.%Y %H:%M:%S')})",
        )
        .mark_circle()
        .encode(
            x=alt.X("real", title="Z'(ω) / Ohm", scale=alt.Scale(domain=xRange)),
            y=alt.X("imaginary", title="Z''(ω) / Ohm", scale=alt.Scale(domain=yRange)),
            order="frequency",
            tooltip=["frequency", "real", "imaginary"],
        )
        .properties(width=600, height=600)
    )

    return Plotdata(
        f"EIS plot - {testeval.title}",
        testeval,
        "eis",
        {"eis": eisDf},
        chart.to_dict(),
    )
