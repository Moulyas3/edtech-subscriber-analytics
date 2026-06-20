"""Subscriber retention and revenue analysis for a subscription learning service.

The package is organised as a small pipeline:

    generate_data  ->  build_database  ->  analysis / churn_model / ab_test  ->  dashboard

Each stage reads the outputs of the previous one from the data/ and reports/
folders, so the modules can be run on their own or together through run_all.
"""

__author__ = "Moulya Shreedhara"
__version__ = "1.0.0"
