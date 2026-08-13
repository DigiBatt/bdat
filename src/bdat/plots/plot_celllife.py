import typing

import numpy as np
import pandas as pd

import altair as alt
import bdat.entities as entities
from bdat.database.storage.entity import Entity
from bdat.database.storage.storage import Storage
from bdat.dataimport import import_rules
from bdat.entities.dataspec.column_spec import Unit
from bdat.entities.dataspec.data_spec import CyclingDataSpec
from bdat.entities.plots import Plotdata
from bdat.plots.plot import plot

from . import altair_theme


@plot("celllife")
def plot_celllife(
    storage: Storage,
    celllife: entities.CellLife,
    dataspec: CyclingDataSpec | None = None,
) -> Plotdata:
    if celllife.plotdata is not None and all(
        [item in celllife.plotdata for item in ["ocv", "dva", "ica"]]
    ):
        ocvDf = pd.DataFrame.from_records(celllife.plotdata["ocv"])
        icaDf = pd.DataFrame.from_records(celllife.plotdata["ica"])
        dvaDf = pd.DataFrame.from_records(celllife.plotdata["dva"])
    else:
        ocvData = []
        dvaData = []
        icaData = []
        for testeval in celllife.evals:
            for e in testeval.evals:
                if not isinstance(
                    e,
                    (
                        entities.ChargeQOCVEval,
                        entities.DischargeQOCVEval,
                        # entities.CPChargeQOCVEval,
                        # entities.CPDischargeQOCVEval,
                    ),
                ):
                    continue
                discharge = isinstance(
                    e, (entities.DischargeQOCVEval, entities.CPDischargeQOCVEval)
                )
                direction = "discharge" if discharge else "charge"
                yFactor = -1 if discharge else 1
                current = e.dischargeCurrent if discharge else e.chargeCurrent
                ocvData.append(
                    pd.DataFrame(
                        {
                            "charge": e.charge,
                            "voltage": e.voltage,
                            "direction": direction,
                            "current": current,
                            "age": e.age,
                            "chargeThroughput": e.chargeThroughput,
                            "temperature": e.temperature,
                            "test": testeval.test.title,
                            "test_id": testeval.test.res_id_or_raise().to_str(),
                        }
                    )
                )
                if e.dvaX and e.smoothDvaY:
                    dvaData.append(
                        pd.DataFrame(
                            {
                                "dvaX": e.dvaX,
                                "dvaY": np.array(e.dvaY) * yFactor,
                                "smoothDvaY": np.array(e.smoothDvaY) * yFactor,
                                "direction": direction,
                                "current": current,
                                "age": e.age,
                                "chargeThroughput": e.chargeThroughput,
                                "temperature": e.temperature,
                                "test": testeval.test.title,
                                "test_id": testeval.test.res_id_or_raise().to_str(),
                            }
                        )
                    )
                if e.icaX and e.smoothIcaY:
                    icaData.append(
                        pd.DataFrame(
                            {
                                "icaX": e.icaX,
                                "icaY": np.array(e.icaY) * yFactor,
                                "smoothIcaY": np.array(e.smoothIcaY) * yFactor,
                                "direction": direction,
                                "current": current,
                                "age": e.age,
                                "chargeThroughput": e.chargeThroughput,
                                "temperature": e.temperature,
                                "test": testeval.test.title,
                                "test_id": testeval.test.res_id_or_raise().to_str(),
                            }
                        )
                    )
        ocvDf = pd.concat(ocvData)
        dvaDf = pd.concat(dvaData)
        icaDf = pd.concat(icaData)

    alt.data_transformers.disable_max_rows()

    brush = alt.selection_interval(empty=True, resolve="union", encodings=["x"])

    capDf = pd.DataFrame.from_records(
        [
            {
                "capacity": cap.capacity,
                "dischargeCurrent": cap.dischargeCurrent,
                "age": cap.age,
                "starttime": cap.starttime,
                "chargeThroughput": cap.chargeThroughput,
            }
            for cap in celllife.capacity
        ]
    )

    capchart = (
        alt.Chart(capDf)
        .mark_point(size=150)
        .encode(
            # alt.X("age:Q", title="age"),
            alt.Y("y:Q", title="capacity / Ah", scale=alt.Scale(zero=True)),
            # color=alt.value("red"),
            alt.Color(
                "absCurrent:Q",
                title="current / A",
                scale=alt.Scale(scheme="goldred", zero=True),
            ),
            tooltip=["y:Q", "dischargeCurrent:Q", "starttime:T"],
        )
        # .add_params(brush)
        .transform_calculate(
            y="abs(datum.capacity)",
            absCurrent="abs(datum.dischargeCurrent)",
            ageDays="datum.age / (3600 * 24)",
        )
    )

    resDf = pd.DataFrame.from_records(
        [
            {
                "impedance": res.impedance,
                "current": res.current,
                "age": res.age,
                "starttime": res.starttime,
                "chargeThroughput": res.chargeThroughput,
            }
            for res in celllife.resistance
        ]
    )

    reschart = (
        alt.Chart(resDf)
        .mark_point(size=100)
        .encode(
            # alt.X("age:Q", title="age"),
            alt.Y("impedance:Q", title="impedance / Ohm"),
            alt.Color(
                "absCurrent:Q",
                title="current / A",
                scale=alt.Scale(scheme="blues", zero=True),
            ),
            # shape=alt.value("triangle-up"),
            shape=alt.condition(
                alt.datum.current > 0,
                alt.value("triangle-up"),
                alt.value("triangle-down"),
            ),
            tooltip=["impedance:Q", "current:Q", "starttime:T"],
        )
        # .add_params(brush)
        .transform_calculate(
            absCurrent="abs(datum.current)", ageDays="datum.age / (3600 * 24)"
        )
    )

    layerchart = alt.layer(capchart, reschart).resolve_scale(
        y="independent", color="independent"
    )

    timechart = layerchart.encode(alt.X("ageDays:Q", title="time / days")).add_params(
        brush
    )  # .transform_calculate(ageDays="datum.age")
    chargechart = layerchart.encode(
        alt.X("chargeThroughput:Q", title="charge throughput / Ah")
    ).add_params(brush)

    ocvBase = (
        alt.Chart(ocvDf)
        .mark_line()
        .encode(
            x=alt.X("charge:Q", title="capacity / Ah"),
            y=alt.Y(
                "voltage:Q",
                title="voltage / V",
                scale=alt.Scale(zero=False),
            ),
            color=alt.Color(
                "ageDays:Q",
                title="age / days",
                scale=alt.Scale(scheme="blues", reverse=True),
            ),
        )
        .transform_calculate(ageDays="datum.age / (3600 * 24)")
        .transform_filter(brush)
    )
    dvaBase = (
        alt.Chart(dvaDf)
        .mark_line()
        .encode(
            x=alt.X("dvaX:Q", title="capacity / Ah"),
            y=alt.Y(
                "smoothDvaY:Q",
                title="diff. voltage / (V / Ah)",
                scale=alt.Scale(zero=False),
            ),
            color=alt.Color(
                "ageDays:Q",
                title="age / days",
                scale=alt.Scale(scheme="reds", reverse=True),
            ),
        )
        .transform_filter(alt.datum.smoothDvaY < 3)
        .transform_calculate(ageDays="datum.age / (3600 * 24)")
        .transform_filter(brush)
    )
    icaChart = (
        alt.Chart(icaDf)
        .mark_line()
        .encode(
            x=alt.X(
                "smoothIcaY:Q",
                title="inc. capacity / (Ah / V)",
                scale=alt.Scale(zero=False),
            ),
            y=alt.Y("icaX:Q", title="voltage / V", scale=alt.Scale(zero=False)),
            color=alt.Color(
                "ageDays:Q",
                title="age / days",
                scale=alt.Scale(scheme="greens", reverse=True),
            ),
            order="icaX:Q",
        )
        .transform_calculate(ageDays="datum.age / (3600 * 24)")
        .transform_filter(brush)
    )

    qocvChartCharge = alt.layer(
        alt.layer(
            ocvBase.transform_filter(alt.datum.direction == "charge"),
            dvaBase.transform_filter(alt.datum.direction == "charge"),
        ).resolve_scale(y="independent", color="independent"),
        icaChart.transform_filter(alt.datum.direction == "charge"),
    ).resolve_scale(x="independent", color="independent")

    qocvChartDischarge = alt.layer(
        alt.layer(
            ocvBase.transform_filter(alt.datum.direction == "discharge"),
            dvaBase.transform_filter(alt.datum.direction == "discharge"),
        ).resolve_scale(y="independent", color="independent"),
        icaChart.transform_filter(alt.datum.direction == "discharge"),
    ).resolve_scale(x="independent", color="independent")

    chart = alt.vconcat(timechart, chargechart, qocvChartCharge, qocvChartDischarge)

    return Plotdata(
        f"plot {celllife.title}",
        celllife,
        "celllife",
        data={"ocv": ocvDf, "dva": dvaDf, "ica": icaDf},
        plot=chart.to_dict(),
    )
