Build Documentation
===================

Install development dependencies:

.. code-block:: bash

   pip install -r requirements-dev.txt

Generate HTML documentation:

.. code-block:: bash

   sphinx-build -b html docs docs/_build/html

The generated documentation entry point will be:

``docs/_build/html/index.html``

Validate the generated OpenAPI specification:

.. code-block:: bash

   python -c "from app.main import create_app; from openapi_spec_validator import validate_spec; validate_spec(create_app().openapi())"
