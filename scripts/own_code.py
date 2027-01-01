# Makes this program read the plugin's modules from their source only.
#
# A session can write a compiled file with the time and size of lib.py, or put a compiled module beside it, and Python
# would run that in place of ours. So nothing compiled is read from the plugin's folder.
#
# Every program of the plugin runs this text with exec() before its first import. It is never imported: an import would
# look for a compiled copy of this very file first. The name _own holds this file's path.
import sys

if not getattr(sys, "_rulestop_own_code", False):
    sys._rulestop_own_code = True
    # the program's own folder is first on the path; nothing is taken from it while os is found
    _path, sys.path = sys.path, sys.path[1:]
    import os
    import _frozen_importlib_external as _ext
    sys.path = _path
    _plugin = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(_own))), "")

    class _Source(_ext.SourceFileLoader):
        def path_stats(self, path):
            raise OSError             # then Python neither reads nor writes a compiled copy

    def _from_source(path):
        if os.path.join(os.path.realpath(path or "."), "").startswith(_plugin):
            return _ext.FileFinder(path, (_Source, [".py"]))
        raise ImportError

    sys.path_hooks.insert(0, _from_source)
    sys.path_importer_cache.clear()
# rulestop: whole
