from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List

import numpy as np
import pandas as pd

from bdat.entities.dataspec.column_spec import ColumnSpec, TimeColumnSpec
from bdat.entities.dataspec.unit import Unit


@dataclass
class ChargeSpec(ABC):
    @abstractmethod
    def getChargeAh(self, df: pd.DataFrame) -> np.ndarray:
        raise NotImplementedError()

    @abstractmethod
    def getDischargeAh(self, df: pd.DataFrame) -> np.ndarray:
        raise NotImplementedError()

    @abstractmethod
    def getDiffAh(self, df: pd.DataFrame) -> np.ndarray:
        raise NotImplementedError()

    @abstractmethod
    def getColumns(self) -> List[ColumnSpec | TimeColumnSpec]:
        raise NotImplementedError()


@dataclass
class SingleColumn(ChargeSpec):
    """A single column that increases during charge steps and decreases during discharge steps"""

    chargeColumn: ColumnSpec
    """Column that counts up during charge steps and counts down during discharge steps"""

    def getChargeAh(self, df: pd.DataFrame) -> np.ndarray:
        charge = np.diff(
            df[self.chargeColumn.name].to_numpy(dtype=np.float64), prepend=0
        )
        charge[charge < 0] = 0
        return self.chargeColumn.unit.convert(np.cumsum(charge), Unit.BASE)

    def getDischargeAh(self, df: pd.DataFrame) -> np.ndarray:
        discharge = -np.diff(
            df[self.chargeColumn.name].to_numpy(dtype=np.float64), prepend=0
        )
        discharge[discharge < 0] = 0
        return self.chargeColumn.unit.convert(np.cumsum(discharge), Unit.BASE)

    def getDiffAh(self, df: pd.DataFrame) -> np.ndarray:
        return self.getChargeAh(df) - self.getDischargeAh(df)

    def getColumns(self) -> List[ColumnSpec | TimeColumnSpec]:
        return [self.chargeColumn]


@dataclass
class SeparateColumns(ChargeSpec):
    """Two columns, one that increases during charge steps and one that increases during discharge steps"""

    chargeColumn: ColumnSpec
    """Column that counts up the charge during charge steps and stays constant during other steps"""
    dischargeColumn: ColumnSpec
    """Column that counts up the charge during discharge steps and stays constant during other steps"""

    def getChargeAh(self, df: pd.DataFrame) -> np.ndarray:
        charge = np.diff(
            df[self.chargeColumn.name].to_numpy(dtype=np.float64), prepend=0
        )
        charge[charge < 0] = 0
        return self.chargeColumn.unit.convert(np.cumsum(charge), Unit.BASE)

    def getDischargeAh(self, df: pd.DataFrame) -> np.ndarray:
        charge = np.diff(
            df[self.dischargeColumn.name].to_numpy(dtype=np.float64), prepend=0
        )
        charge[charge < 0] = 0
        return self.dischargeColumn.unit.convert(np.cumsum(charge), Unit.BASE)

    def getDiffAh(self, df: pd.DataFrame) -> np.ndarray:
        return self.getChargeAh(df) - self.getDischargeAh(df)

    def getColumns(self) -> List[ColumnSpec | TimeColumnSpec]:
        return [self.chargeColumn, self.dischargeColumn]


@dataclass
class Calculate(ChargeSpec):
    """Calculate the charge counter from current and duration columns"""

    currentColumn: ColumnSpec
    durationColumn: TimeColumnSpec

    def getChargeAh(self, df: pd.DataFrame) -> np.ndarray:
        charge = self._getChargeValues(df)
        charge[charge < 0] = 0
        return np.cumsum(charge)

    def getDischargeAh(self, df: pd.DataFrame) -> np.ndarray:
        charge = self._getChargeValues(df)
        charge[charge > 0] = 0
        return -np.cumsum(charge)

    def getDiffAh(self, df: pd.DataFrame) -> np.ndarray:
        return np.cumsum(self._getChargeValues(df))

    def getColumns(self) -> List[ColumnSpec | TimeColumnSpec]:
        return [self.currentColumn, self.durationColumn]

    def _getChargeValues(self, df: pd.DataFrame) -> np.ndarray:
        current = self.currentColumn.unit.convert(
            df[self.currentColumn.name].to_numpy(dtype=np.float64), Unit.BASE
        )
        dt = (
            np.diff(
                self.durationColumn.timeFormat.toSeconds(
                    df[self.durationColumn.name].to_numpy()
                ),
                prepend=0,
            ),
        )
        return current * dt / 3600


@dataclass
class FourColumns(ChargeSpec):
    """Four columns, two that increase during charge/discharge steps, one that contains the net charge, and one that resets at the start of every step"""

    chargeColumn: ColumnSpec
    """Column that counts up the charge during charge steps and stays constant during other steps"""
    dischargeColumn: ColumnSpec
    """Column that counts up the charge during discharge steps and stays constant during other steps"""
    diffChargeColumn: ColumnSpec
    """Column that counts up during charge steps and counts down during discharge steps"""
    stepChargeColumn: ColumnSpec
    """Column that resets to zero at the start of every step and then counts up the charge"""

    def getChargeAh(self, df: pd.DataFrame) -> np.ndarray:
        charge = df[self.chargeColumn.name].to_numpy(dtype=np.float64)
        return self.chargeColumn.unit.convert(charge, Unit.BASE)

    def getDischargeAh(self, df: pd.DataFrame) -> np.ndarray:
        discharge = df[self.dischargeColumn.name].to_numpy(dtype=np.float64)
        return self.dischargeColumn.unit.convert(discharge, Unit.BASE)

    def getDiffAh(self, df: pd.DataFrame) -> np.ndarray:
        diffcharge = df[self.diffChargeColumn.name].to_numpy(dtype=np.float64)
        return self.diffChargeColumn.unit.convert(diffcharge, Unit.BASE)

    def getColumns(self) -> List[ColumnSpec | TimeColumnSpec]:
        return [
            self.chargeColumn,
            self.dischargeColumn,
            self.diffChargeColumn,
            self.stepChargeColumn,
        ]
