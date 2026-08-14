#! /usr/bin/env python3

import os

if not "PREFECT_API_URL" in os.environ:
    os.environ["PREFECT_API_URL"] = "http://127.0.0.1:4200/api"

import flows

flows.steps.serve(name="steps-test")
