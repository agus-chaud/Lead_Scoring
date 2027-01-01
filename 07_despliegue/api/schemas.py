from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from reglas import MAXIMOS


class RegistroEntrada(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: Annotated[int, Field(..., alias="id")]
    origen: Annotated[str | None, Field(default=None, alias="origen")]
    fuente: Annotated[str | None, Field(default=None, alias="fuente")]
    no_enviar_email: Annotated[str | None, Field(default=None, alias="no_enviar_email")]
    visitas_total: Annotated[float | None, Field(default=None, alias="visitas_total", ge=0, le=MAXIMOS["visitas_total"])]
    tiempo_en_site_total: Annotated[float | None, Field(default=None, alias="tiempo_en_site_total", ge=0)]
    paginas_vistas_visita: Annotated[float | None, Field(default=None, alias="paginas_vistas_visita", ge=0, le=MAXIMOS["paginas_vistas_visita"])]
    ult_actividad: Annotated[str | None, Field(default=None, alias="ult_actividad")]
    ambito: Annotated[str | None, Field(default=None, alias="ambito")]
    ocupacion: Annotated[str | None, Field(default=None, alias="ocupacion")]
    score_actividad: Annotated[float | None, Field(default=None, alias="score_actividad", ge=0)]
    score_perfil: Annotated[float | None, Field(default=None, alias="score_perfil", ge=0)]
    descarga_lm: Annotated[str | None, Field(default=None, alias="descarga_lm")]


# An empty batch is a client mistake: answer 422 instead of failing inside the model.
Lote = Annotated[list[RegistroEntrada], Field(min_length=1)]


class ScoringSalida(BaseModel):
    id: int
    score: float
    prediccion: int
    avisos: list[str] = []


class Factor(BaseModel):
    variable: str
    valor: str | float | int | None
    contribucion_logit: float
    efecto: Literal["sube", "baja", "neutro"]
    multiplicador_odds: float


class Banderas(BaseModel):
    datos_faltantes: list[str]
    variables_sensibles_leakage: list[str]
    valores_no_reconocidos: list[str] = []


class ExplicacionSalida(BaseModel):
    id: int
    score: float
    prediccion: int
    logit: float
    logit_referencia: float
    score_referencia: float
    factores: list[Factor]
    banderas: Banderas
