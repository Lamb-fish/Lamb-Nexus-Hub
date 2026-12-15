import json
import logging


class SafeFormatter(logging.Formatter):
    """Omit URLs, exception values and local variables from deployed request logs."""

    def format(self, record):
        request = getattr(record, "request", None)
        match = getattr(request, "resolver_match", None)
        return json.dumps(
            {
                "time": self.formatTime(record),
                "level": record.levelname,
                "source": record.name,
                "status": getattr(record, "status_code", None),
                "route": getattr(match, "route", None),
                "exception": record.exc_info[0].__name__
                if record.exc_info and record.exc_info[0]
                else None,
            }
        )
