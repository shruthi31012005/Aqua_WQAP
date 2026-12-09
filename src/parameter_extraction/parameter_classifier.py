# parameter_classifier.py
from src.parameter_extraction.parameter_normalizer import (

    classify_parameter
)


# =========================================================
# GET PARAMETER CATEGORY
# =========================================================

def get_parameter_category(parameter):

    category = classify_parameter(
        parameter
    )

    # -----------------------------------------------------
    # DEBUG UNKNOWN PARAMETERS
    # -----------------------------------------------------

    if category == "unknown":

        print(

            f"\nUNKNOWN PARAMETER: "

            f"{parameter}"
        )

    return category