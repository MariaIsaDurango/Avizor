"""Pruebas de humo para el artefacto BETO ONNX candidato.

El artefacto se descarga antes de ejecutar pytest. Estas pruebas nunca acceden
a la red y omiten el candidato cuando no se configura en la CI general.
El paquete usa none/spam/fraud; el backend los traduce a green/amber/red.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort
import pytest
from tokenizers import Tokenizer

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_DIR = PROJECT_ROOT / "backend" / "models" / "avizor-3c-onnx"
EXPECTED_LABELS = ("none", "spam", "fraud")
SAMPLE_TEXT = "Su cuenta está bloqueada. Verifique sus datos en este enlace."


@dataclass(frozen=True)
class ModelArtifact:
    """Sesión y metadatos necesarios para inferir con un paquete del backend."""

    session: ort.InferenceSession
    tokenizer: Tokenizer
    labels: tuple[str, ...]
    max_length: int


@pytest.fixture(scope="module")
def model_artifact() -> ModelArtifact:
    """Carga el candidato local, sin descargarlo durante la prueba."""
    configured_dir = os.environ.get("ML_MODEL_DIR")
    model_dir = (
        Path(configured_dir).expanduser().resolve()
        if configured_dir is not None
        else DEFAULT_MODEL_DIR
    )
    if not model_dir.is_dir():
        if configured_dir is not None:
            pytest.fail(f"ML_MODEL_DIR no existe: {model_dir}")
        pytest.skip(
            "No hay modelo candidato local; configura ML_MODEL_DIR para validarlo."
        )

    config_path = model_dir / "avizor_classifier.json"
    if not config_path.is_file():
        pytest.fail(f"Falta la configuración obligatoria: {config_path}")

    config = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        pytest.fail(
            f"La configuración del candidato no es un objeto JSON: {config_path}"
        )
    labels = config.get("labels")
    if not isinstance(labels, list) or tuple(labels) != EXPECTED_LABELS:
        pytest.fail(
            "Las clases del candidato deben ser "
            f"{EXPECTED_LABELS}; se recibió {labels!r}."
        )

    max_length = config.get("max_length")
    if not isinstance(max_length, int) or max_length < 1:
        pytest.fail("La configuración debe incluir un max_length entero positivo.")

    onnx_filename = config.get("onnx_file")
    tokenizer_filename = config.get("tokenizer_file")
    if not isinstance(onnx_filename, str) or not isinstance(tokenizer_filename, str):
        pytest.fail("La configuración debe indicar onnx_file y tokenizer_file.")

    onnx_path = model_dir / onnx_filename
    tokenizer_path = model_dir / tokenizer_filename
    for required_path in (onnx_path, tokenizer_path):
        if not required_path.is_file():
            pytest.fail(f"Falta un archivo obligatorio del candidato: {required_path}")

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=max_length)
    session = ort.InferenceSession(
        str(onnx_path),
        providers=["CPUExecutionProvider"],
    )
    return ModelArtifact(
        session=session,
        tokenizer=tokenizer,
        labels=tuple(labels),
        max_length=max_length,
    )


@pytest.fixture(scope="module")
def inference_output(
    model_artifact: ModelArtifact,
) -> tuple[str, np.ndarray, int]:
    """Ejecuta una inferencia real con texto sintético y tensores del tokenizer."""
    encoding = model_artifact.tokenizer.encode(SAMPLE_TEXT)
    if len(encoding.ids) > model_artifact.max_length:
        pytest.fail("El tokenizer excedió el max_length configurado.")

    input_columns = {
        "input_ids": encoding.ids,
        "attention_mask": encoding.attention_mask,
        "token_type_ids": encoding.type_ids,
    }
    inputs = model_artifact.session.get_inputs()
    input_names = {item.name for item in inputs}
    if not {"input_ids", "attention_mask"}.issubset(input_names):
        pytest.fail(
            "El modelo debe aceptar input_ids y attention_mask; "
            f"recibió {sorted(input_names)}."
        )
    if not input_names.issubset(input_columns):
        pytest.fail(f"Entradas ONNX no soportadas por el paquete: {input_names}.")

    feed = {
        name: np.asarray([input_columns[name]], dtype=np.int64) for name in input_names
    }
    sequence_length = len(encoding.ids)
    output_metadata = model_artifact.session.get_outputs()
    if len(output_metadata) != 1:
        pytest.fail(
            f"Se esperaba una salida ONNX, se recibieron {len(output_metadata)}."
        )

    output_name = output_metadata[0].name
    if len(output_metadata[0].shape) != 2 or output_metadata[0].shape[-1] != 3:
        pytest.fail(
            "La salida ONNX debe tener forma (batch_size, 3); "
            f"se recibió {output_metadata[0].shape}."
        )
    if output_name not in {"logits", "probabilities"}:
        pytest.fail(
            "La salida ONNX debe llamarse logits o probabilities; "
            f"se recibió {output_name!r}."
        )

    output = np.asarray(
        model_artifact.session.run([output_name], feed)[0],
        dtype=np.float64,
    )
    return output_name, output, sequence_length


def test_candidate_signature_matches_beto_contract(
    model_artifact: ModelArtifact,
    inference_output: tuple[str, np.ndarray, int],
) -> None:
    """Comprueba entradas de secuencia y las tres clases del paquete Avizor."""
    input_metadata = model_artifact.session.get_inputs()
    assert {item.name for item in input_metadata} >= {
        "input_ids",
        "attention_mask",
    }
    assert all(len(item.shape) == 2 for item in input_metadata)
    assert inference_output[2] <= model_artifact.max_length
    for item in input_metadata:
        if isinstance(item.shape[1], int):
            assert inference_output[2] == item.shape[1]
    assert model_artifact.labels == EXPECTED_LABELS


def test_candidate_inference_returns_three_finite_scores(
    inference_output: tuple[str, np.ndarray, int],
) -> None:
    """Verifica que la inferencia produce un score finito por cada clase."""
    _, output, _ = inference_output
    assert output.shape == (1, 3)
    assert np.isfinite(output).all()


def test_candidate_probabilities_sum_to_one(
    inference_output: tuple[str, np.ndarray, int],
) -> None:
    """Aplica softmax a logits y comprueba la normalización de probabilidades."""
    output_name, output, _ = inference_output
    if output_name == "logits":
        shifted = output - np.max(output, axis=1, keepdims=True)
        exponentials = np.exp(shifted)
        probabilities = exponentials / np.sum(exponentials, axis=1, keepdims=True)
    else:
        probabilities = output

    assert np.isfinite(probabilities).all()
    assert np.all((probabilities >= 0.0) & (probabilities <= 1.0))
    assert probabilities.sum(axis=1) == pytest.approx(np.array([1.0]), abs=1e-5)
