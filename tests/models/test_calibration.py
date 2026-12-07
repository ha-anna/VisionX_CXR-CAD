import pytest

from src.models.inference import validate_temperatures

LABELS = ["Atelectasis", "Cardiomegaly"]


def config_with(temperatures):
    return {"class_names": LABELS, "temperatures": temperatures}


def test_positive_temperatures_are_accepted():
    validate_temperatures(config_with({"Atelectasis": 0.7, "Cardiomegaly": 1}))


@pytest.mark.parametrize(
    "temperatures",
    [
        None,
        {"Atelectasis": 0.7},  # a label without a temperature
        {"Atelectasis": 0.7, "Cardiomegaly": 0.6, "Hernia": 0.6},  # an unknown label
        {"Atelectasis": 0.7, "Cardiomegaly": 0},
        {"Atelectasis": 0.7, "Cardiomegaly": -0.6},
        {"Atelectasis": 0.7, "Cardiomegaly": float("nan")},
        {"Atelectasis": 0.7, "Cardiomegaly": float("inf")},
        {"Atelectasis": 0.7, "Cardiomegaly": "0.6"},
        {"Atelectasis": 0.7, "Cardiomegaly": True},
    ],
)
def test_invalid_temperatures_are_rejected(temperatures):
    with pytest.raises(ValueError, match="temperature"):
        validate_temperatures(config_with(temperatures))
