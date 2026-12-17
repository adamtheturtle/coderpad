|Build Status| |PyPI|

coderpad-py
===========

Python library for the CoderPad Interview and Screen APIs.

Installation
------------

.. code-block:: shell

   pip install coderpad-py

This is tested on Python |minimum-python-version|\+.

Getting Started
---------------

.. code-block:: python

   """Example usage."""

   import sys

   from coderpad.client import CoderPad

   client = CoderPad(api_key="your-api-key")
   pad = client.pads.create(title="Interview", language="python")
   _ = sys.stdout.write(pad.title)
   for listed_pad in client.pads.list():
       _ = sys.stdout.write(listed_pad.title)
   org = client.organization.get()
   _ = sys.stdout.write(org.organization_name)
   for user in client.organization.users.list():
       _ = sys.stdout.write(user.email)

The organization users endpoint also supports server-side email filtering:

.. code-block:: python

   """Filter organization users by email."""

   from coderpad.client import CoderPad

   client = CoderPad(api_key="your-api-key")
   users = client.organization.users.list(email="person@example.com")

The equivalent asynchronous operation is ``await client.organization.users.list(email="person@example.com")``.

HTTPX2 transports
-----------------

HTTPX remains the default client family.
To opt in to HTTPX2, construct the HTTPX2 transport explicitly and pass it to the client.
The standard ``coderpad-py`` installation includes both client families.

.. code-block:: python

   """Configure CoderPad to use HTTPX2."""

   import sys

   import httpx2

   from coderpad.client import CoderPad
   from coderpad.transports import HTTPX2Transport

   transport = HTTPX2Transport(timeout=httpx2.Timeout(timeout=10))
   with CoderPad(api_key="your-api-key", transport=transport) as client:
       _ = sys.stdout.write(client.base_url)

Use ``AsyncHTTPX2Transport`` with ``AsyncCoderPad`` for asynchronous calls.
The ``limits``, ``proxy`` and ``timeout`` arguments passed to these transports accept HTTPX2 configuration objects.
Do not pass equivalent ``httpx`` objects across the package boundary.
If the Screen API should also use HTTPX2, pass a separate HTTPX2 transport as ``screen_transport``.

Existing HTTPX users do not need to change anything.
Migrating to HTTPX2 only requires selecting the new transport.
The CoderPad client methods and returned models are unchanged.

CoderPad Screen
---------------

Screen uses a separate API key and host from Interview:

.. code-block:: python

   """List Screen campaigns and candidate tests."""

   from coderpad import CoderPad

   client = CoderPad(
       api_key="your-interview-api-key",
       screen_api_key="your-screen-api-key",
   )
   campaigns = client.screen.campaigns.list()
   page = client.screen.tests.list(campaign_id=campaigns[0].id, limit=50)
   assert page.pagination is not None

Screen test listings use offset pagination.
While ``page.pagination.has_more_items`` is true, request the next page with ``start=page.pagination.next_start``.
Use ``SCREEN_EU_BASE_URL`` as ``screen_base_url`` for EU-hosted organizations.
All Screen operations have equivalent methods on ``AsyncCoderPad``.


Full Documentation
------------------

See the `full documentation <https://adamtheturtle.github.io/coderpad/>`__.

.. |Build Status| image:: https://github.com/adamtheturtle/coderpad/actions/workflows/ci.yml/badge.svg?branch=main
   :target: https://github.com/adamtheturtle/coderpad/actions
.. |PyPI| image:: https://badge.fury.io/py/coderpad-py.svg
   :target: https://badge.fury.io/py/coderpad-py
.. |minimum-python-version| replace:: 3.13

Environment discovery
---------------------

Use ``client.languages.list()`` to discover available environments and ``client.languages.get(language="multifile_python")`` to retrieve starter code and environment context before authoring a project.
Both methods return the complete catalog JSON and are also available on ``AsyncCoderPad``.

Create a project pad with ``client.pads.create(language="multifile_python")``.
Pass ``file_contents`` using ``QuestionFileContent`` overlays, or pass a ``zip_file`` or ``directory`` path to replace the template files.
A question ID and starter content are mutually exclusive.
Project pad responses can have null language and contents.
Retrieve files through ``client.pads.get_environment(environment_id=...)`` using the pad's environment IDs.

Review and campaign operations
------------------------------

The operation inventory in ``tests/operations.txt`` maps each HTTP operation to the same public method on both clients.
Use the cursor from each catalogue page to fetch changes.
A pending artifact index or file returns ``None``.
An empty final file returns an empty string.

.. code-block:: python

   """Read a catalog page and campaign settings."""

   from coderpad import AsyncCoderPad, CoderPad
   from coderpad.review import Automation, ContentPage


   def read_catalogue(*, client: CoderPad) -> ContentPage:
       """Get the first page of organization questions."""
       return client.organization.content_items(library="org")


   async def read_campaign(*, client: AsyncCoderPad) -> Automation:
       """Get the saved rules for one campaign."""
       # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
       return await client.screen.campaigns.automation(campaign_id=1)


   __all__ = ["read_campaign", "read_catalogue"]

Adding an external question creates and activates a new environment on every call.
Saving automation replaces the complete configuration.
Disabling it removes the rules.

Use ``client.screen.campaigns.page(limit=50, archived=False)`` for filtered results.
Pass ``page.pagination.next_cursor`` with the same filters to request the next page.
Calling ``client.screen.campaigns.list()`` still returns all campaigns.
Use ``ScreenQuestionFilters(cursor=..., team_id=...)`` for a team question page.

To filter Interview environments, pass ``environment_type="project_template"`` or ``environment_type="single_file"``.
Use ``is_draft=True`` to list, create or update draft questions.
