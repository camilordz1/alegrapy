from typing import Any, Dict, Iterator, List, Optional, Union

from alegrapy._create_once import (contains_marker, marker_for, payload_with_marker,
                                 run_create_once_with_outcome, validate_dedup_key,
                                 validate_lookup_date, validate_lookup_pages,
                                 validate_verify_window, validate_with_outcome)
from alegrapy._listing import build_list_params
from alegrapy.actions import Actions, validate_id

_BILL_ORDER_FIELDS = frozenset({"date", "name", "dueDate"})
_BILL_ENUMS = {
    "status": frozenset({"open", "closed", "void"}),
    "type": frozenset({"bill", "supportDocument", "all"}),
}
_BILL_DATE_KEYS = ("date", "dueDate")


def _provider_id_of(value: Any) -> Any:
    return value.get("id") if isinstance(value, dict) else value


class Bills(Actions):
    """Operations related to supplier bills (facturas de proveedor) endpoint."""
    endpoint: str = "bills"

    def __init__(self, client: Optional['AlegraClient'] = None) -> None:
        """Initialize the resource."""
        super().__init__(client)

    def list(self, start: int = 0, limit: int = 30, **kwargs: Any) -> List[Any]:
        """List supplier bills.

        ``order_field`` (``date``, ``name``, ``dueDate``) and ``order_direction``
        (``ASC``, ``DESC``) are sent only when passed by the caller.
        """
        params = build_list_params(
            start,
            limit,
            kwargs,
            order_fields=_BILL_ORDER_FIELDS,
            enums=_BILL_ENUMS,
            date_keys=_BILL_DATE_KEYS,
        )
        return self.client.query('get', self._collection_url(), params=params)

    def iter_all(self, max_items: Optional[int] = None, page_size: int = 30,
                 **filters: Any) -> Iterator[Any]:
        """Iterate lazily over supplier bills, validating filters eagerly."""
        build_list_params(
            0,
            page_size,
            filters,
            order_fields=_BILL_ORDER_FIELDS,
            enums=_BILL_ENUMS,
            date_keys=_BILL_DATE_KEYS,
        )
        return super().iter_all(max_items=max_items, page_size=page_size, **filters)

    def reconcile(self, dedup_key: str, provider_id: Union[int, str],
                  lookup_pages: int = 2, *, date: Any = None) -> Optional[Dict[str, Any]]:
        """Return the newest provider document carrying ``dedup_key``, or ``None``.

        Bills and support documents are both scanned (``type=all``), void ones
        included, so callers should check ``status``. With ``date``, up to
        ``lookup_pages * 30`` documents of that day are scanned first, then the
        newest ``lookup_pages * 30`` of the provider by document date. A record
        whose ``provider`` is ``null`` or another id does not match; a record that
        omits the key still matches.

        Args:
            dedup_key (str): Key used when the document was created with ``create_once``.
            provider_id (int or str): Provider whose documents are scanned.
            lookup_pages (int): Number of 30-record pages to scan per pass (default 2).
            date (datetime.date or str, optional): Document date (``YYYY-MM-DD``).

        Returns:
            dict, optional: The matching document, or ``None`` when not found.

        Raises:
            ValueError: If the key, provider id, ``lookup_pages`` or ``date`` are invalid.
        """
        key = validate_dedup_key(dedup_key)
        pages = validate_lookup_pages(lookup_pages)
        lookup_date = validate_lookup_date(date)
        provider = validate_id(provider_id)
        marker = marker_for(key)

        date_filters = [{"date": lookup_date}, {}] if lookup_date is not None else [{}]
        for extra in date_filters:
            for bill in self.iter_all(max_items=pages * 30, type="all", client_id=provider,
                                      order_field="date", order_direction="DESC", **extra):
                if not contains_marker(bill, marker):
                    continue
                if ("provider" in bill
                        and str(_provider_id_of(bill["provider"])) != str(provider)):
                    continue
                return bill
        return None

    def create_once(self, params: Dict[str, Any], dedup_key: str, *,
                    on_unverified: str = "retry", verify_window: float = 30.0,
                    lookup_pages: int = 2, precheck: bool = True,
                    with_outcome: bool = False) -> Any:
        """Create a bill or support document at most once per ``dedup_key``.

        Same contract as :meth:`Payments.create_once`: the marker
        ``alegrapy:dedup:<key>`` is appended to ``observations``, looked up before
        posting (``precheck``) and after an ambiguous failure for ``verify_window``
        seconds. ``on_unverified="retry"`` POSTs at most twice, ``"raise"`` once.
        ``"retry"`` reduces but does not eliminate duplicates, and two processes
        using one key concurrently can both miss the precheck.

        Note:
            When emission (``stamp.generateStamp``) fails, Alegra still creates the
            document. After a definitive API error, call :meth:`reconcile` with the
            same key before concluding that nothing was created.

        Args:
            params (dict): Payload for ``create``. ``params["provider"]`` (bare id or
                ``{"id": x}``) is required; ``params["date"]``, when present, narrows
                the lookup.
            dedup_key (str): Stable key for this logical creation, 1..64 chars of
                letters, digits, ``_``, ``.``, ``:`` or ``-``.
            on_unverified (str): ``"retry"`` (default) or ``"raise"``.
            verify_window (float): Seconds to look for the document after an ambiguous
                failure (default 30).
            lookup_pages (int): Pages of 30 documents scanned on each pass (default 2).
            precheck (bool): Look for the marker before posting (default True).
            with_outcome (bool): Return a :class:`CreateOnceResult` instead of the
                bare record (default False).

        Returns:
            Any: The created (or previously existing) document, or a
            :class:`CreateOnceResult` when ``with_outcome=True``.

        Raises:
            ValueError: If the key, provider, date, options or observations length
                are invalid; nothing is sent.
            AlegraAPIError: The original error for a non-ambiguous failure.
            AlegraUnverifiedCreateError: When an ambiguous create cannot be verified.
        """
        key = validate_dedup_key(dedup_key)
        if on_unverified not in ("retry", "raise"):
            raise ValueError("on_unverified must be 'retry' or 'raise'")
        validate_verify_window(verify_window)
        validate_lookup_pages(lookup_pages)
        validate_with_outcome(with_outcome)
        if not isinstance(params, dict):
            raise ValueError("params must be a dict")
        raw_provider = _provider_id_of(params.get("provider"))
        if raw_provider is None:
            raise ValueError(
                "params['provider'] must provide the provider id used for the dedup lookup"
            )
        provider = validate_id(raw_provider)
        date = validate_lookup_date(params.get("date"))
        payload = payload_with_marker(params, key)

        result = run_create_once_with_outcome(
            post=self.create,
            lookup=lambda: self.reconcile(key, provider, lookup_pages, date=date),
            payload=payload,
            dedup_key=key,
            client_id=provider,
            resource=self.endpoint,
            on_unverified=on_unverified,
            verify_window=verify_window,
            lookup_pages=lookup_pages,
            precheck=precheck,
            log_path=f"/{self.endpoint}",
        )
        return result if with_outcome else result.record

    def close(self, id: Union[int, str], date: Any, category: Union[int, str, Dict[str, Any]],
              observations: Optional[str] = None) -> Any:
        """Close a supplier bill by writing off its pending balance (``POST /bills/{id}/close``).

        Note:
            Alegra requires ``date`` to be later than the bill's creation date.
        """
        endpoint = self._resource_url(id, "close")
        close_date = validate_lookup_date(date)
        if close_date is None:
            raise ValueError("date is required")

        raw_cat = category.get("id") if isinstance(category, dict) else category
        if raw_cat is None:
            raise ValueError("category id is required")
        cat_id = validate_id(raw_cat)

        body: Dict[str, Any] = {"date": close_date, "category": {"id": cat_id}}
        if observations is not None:
            if not isinstance(observations, str) or len(observations) > 500:
                raise ValueError("observations must be a string of at most 500 characters")
            body["observations"] = observations
        return self.client.query('post', endpoint, data=body)

    def add_comment(self, id: Union[int, str], comments: Union[str, List[str]]) -> Any:
        """Add comment(s) to a supplier bill (``POST /bills/{id}/comments``).

        Returns Alegra's response unchanged (typically ``{"code": 201, "message": <bill>}``
        inside an HTTP 200).
        """
        endpoint = self._resource_url(id, "comments")
        if isinstance(comments, str):
            if not comments.strip():
                raise ValueError("comments must not be empty")
            payload_comments: Union[str, List[str]] = comments
        elif isinstance(comments, list) and comments and all(
            isinstance(c, str) and c.strip() for c in comments
        ):
            payload_comments = comments
        else:
            raise ValueError("comments must be a non-empty string or non-empty list of strings")
        return self.client.query('post', endpoint, data={"comments": payload_comments})

    def delete_attachment(self, attachment_id: Union[int, str]) -> Any:
        """Delete a bill attachment by attachment ID (``DELETE /bills/attachment/{id}``)."""
        valid_id = validate_id(attachment_id)
        endpoint = f"{self.client.url}{self.endpoint}/attachment/{valid_id}"
        return self.client.query('delete', endpoint)
