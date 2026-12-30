import logging
from .config import proxy_config
from .tg_proxy import _run

_proxy_log = logging.getLogger('tg-mtproto-proxy')
_proxy_log.addHandler(logging.NullHandler())
_proxy_log.propagate = False

__all__ = ["proxy_config", "_run"]
