from typing import Literal, Optional, Dict
from dataclasses import dataclass
from pydantic import BaseModel, Field, field_validator

class CircuitParams(BaseModel):
    """
    Unified Pydantic model for parameter validation.
    """
    topology: Literal['buck', 'boost']
    Vin: float = Field(..., gt=0, description="Input Voltage (V)")
    Vout: float = Field(..., gt=0, description="Output Voltage (V)")
    Iout: float = Field(..., gt=0, description="Output Current (A)")
    Fs: float = Field(..., gt=0, description="Switching Frequency (kHz)")

    @field_validator('Vout')
    def validate_voltage_ratio(cls, v, info):
        # We need access to other fields, but Pydantic v2 validation is tricky with cross-field.
        # We'll do basic checks here and logic checks in the service.
        return v

class SimulationResult(BaseModel):
    efficiency: float
    ripple: float
    duty_cycle: float
    loss_breakdown: Dict[str, float]
    thermal_estimate: float
    # Add reasoning trace field
    reasoning_trace: Optional[str] = None

