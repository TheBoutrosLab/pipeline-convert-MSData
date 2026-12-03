#!/usr/bin/env python3
"""Normalize mzML spectrum IDs using the declared PSI-MS native ID format."""

import argparse
import hashlib
from io import TextIOBase
from pathlib import Path
import shutil
from xml.parsers import expat
from xml.sax.saxutils import XMLGenerator


# Ordered key-value fields from the PSI-MS native spectrum identifier formats.
NATIVE_ID_FIELDS = {
    "MS:1000768": ("controllerType", "controllerNumber", "scan"),  # Thermo
    "MS:1000769": ("function", "process", "scan"),  # Waters
    "MS:1000770": ("sample", "period", "cycle", "experiment"),  # SCIEX WIFF
    "MS:1000771": ("scan",),  # Bruker/Agilent YEP
    "MS:1000772": ("scan",),  # Bruker BAF
    "MS:1000773": ("file",),  # Bruker FID
    "MS:1000774": ("index",),  # Multiple peak list
    "MS:1000775": ("file",),  # Single peak list
    "MS:1000776": ("scan",),  # Scan number only
    "MS:1000777": ("spectrum",),  # Spectrum identifier
    "MS:1000823": ("declaration", "collection", "scan"),  # Bruker U2
    "MS:1000929": ("source", "start", "end"),  # Shimadzu Biotech
    "MS:1001186": ("frame", "scan"),  # MOBILion MBI
    "MS:1001480": ("jobRun", "spotLabel", "spectrum"),  # SCIEX TOF/TOF
    "MS:1001508": ("scanId",),  # Agilent MassHunter
    "MS:1001526": ("databasekey",),  # Integer database key
    "MS:1001528": ("query",),  # Mascot
    "MS:1001531": ("databasekey",),  # ProteinScape
    "MS:1001532": ("databasekey",),  # String database key
    "MS:1001559": ("file",),  # SCIEX TOF/TOF T2D
    "MS:1002532": ("frame", "scan", "frameType"),  # UIMF
    "MS:1002818": ("frame", "scan"),  # Bruker TDF
    "MS:1002898": ("scan",),  # Shimadzu Biotech QTOF
    "MS:1003283": ("frame",),  # Bruker TSF
}
OPAQUE_NATIVE_ID_FORMATS = {"MS:1000824", "MS:1001530", "MS:1001562", "MS:1002303"}
SOURCE_FILE = ("mzML", "fileDescription", "sourceFileList", "sourceFile")
PARAM_GROUP = ("mzML", "referenceableParamGroupList", "referenceableParamGroup")
RUN = ("mzML", "run")
SPECTRUM = ("mzML", "run", "spectrumList", "spectrum")
CHROMATOGRAM = ("mzML", "run", "chromatogramList", "chromatogram")
INDEX = ("indexedmzML", "indexList", "index")
PARAMETERS = {"referenceableParamGroupRef", "cvParam", "userParam"}


def local_name(name):
    """Return the local part of a qualified XML name."""
    return name.rsplit(":", 1)[-1]


def parse_mzml(source, handler):
    """Stream mzML events without loading binary arrays into memory."""
    parser = expat.ParserCreate()
    parser.StartElementHandler = handler.start
    parser.EndElementHandler = handler.end
    parser.CharacterDataHandler = handler.text
    if isinstance(handler, MzmlWriter):
        parser.CommentHandler = handler.comment
        parser.ProcessingInstructionHandler = handler.xml.processingInstruction

    def reject_doctype(*_args):
        raise ValueError("mzML must not contain a DOCTYPE")

    parser.StartDoctypeDeclHandler = reject_doctype
    with source.open("rb") as stream:
        parser.ParseFile(stream)


def canonical_id(identifier, fields):
    """Rebuild an unambiguous key-value ID in the declared field order."""
    values = {}
    for token in identifier.split():
        key, _, value = token.partition("=")
        if not key or not value or key in values:
            return identifier
        values[key] = value
    if not all(field in values for field in fields):
        return identifier
    return " ".join(f"{field}={values[field]}" for field in fields)


class NativeIdFormats:
    """Resolve the declared native ID format of each spectrum's source file."""

    def __init__(self):
        self.source_files = {}
        self.param_groups = {}
        self.active_params = []
        self.source_fields = {}
        self.default_fields = ()

    def read(self, path, attrs):
        """Collect source-file CV parameters and resolve them at the run header."""
        if path == SOURCE_FILE:
            self.active_params = self.source_files.setdefault(attrs["id"], [])
        elif path == PARAM_GROUP:
            self.active_params = self.param_groups.setdefault(attrs["id"], [])
        elif path in {SOURCE_FILE + ("cvParam",), SOURCE_FILE + ("referenceableParamGroupRef",),
                      PARAM_GROUP + ("cvParam",)}:
            self.active_params.append(attrs)
        elif path == RUN:
            self.source_fields = {
                source: self.resolve(params) for source, params in self.source_files.items()
            }
            default_source = attrs.get("defaultSourceFileRef")
            if default_source is None and len(self.source_fields) == 1:
                default_source = next(iter(self.source_fields))
            self.default_fields = self.source_fields.get(default_source, ())

    def resolve(self, params):
        """Return fields when a single supported native ID format is declared."""
        accessions = set()
        for param in params:
            cv_params = self.param_groups.get(param["ref"], ()) if "ref" in param else (param,)
            for cv in cv_params:
                accession = cv.get("accession")
                if (accession in NATIVE_ID_FIELDS or accession in OPAQUE_NATIVE_ID_FORMATS
                        or "nativeid format" in cv.get("name", "").casefold()):
                    accessions.add(accession)
        if len(accessions) == 1:
            return NATIVE_ID_FIELDS.get(next(iter(accessions)), ())
        return ()

    def normalize(self, attrs):
        """Normalize using the spectrum source file native ID format."""
        identifier = attrs["id"]
        source = attrs.get("sourceFileRef")
        fields = self.default_fields if source is None else self.source_fields.get(source, ())
        return canonical_id(identifier, fields) if fields else identifier


class SpectrumIds:
    """Collect ID changes and index metadata before writing output."""

    def __init__(self):
        self.path = []
        self.ids = set()
        self.duplicates = set()
        self.changes = {}
        self.index_kind = None
        self.index_metadata = {}
        self.formats = NativeIdFormats()

    def start(self, name, attrs):
        """Record spectrum IDs and optional index entry attributes."""
        self.path.append(local_name(name))
        path = tuple(self.path)
        if len(path) == 1 and path[0] not in {"mzML", "indexedmzML"}:
            raise ValueError(f"Expected mzML or indexedmzML, found {name}")
        if path[:2] == ("indexedmzML", "mzML"):
            path = path[1:]
        if path == SPECTRUM:
            original = attrs["id"]
            normalized = self.formats.normalize(attrs)
            if normalized in self.ids:
                self.duplicates.add(normalized)
            self.ids.add(normalized)
            if normalized != original:
                self.changes[original] = normalized
        elif path == INDEX:
            self.index_kind = attrs.get("name")
        elif path == INDEX + ("offset",) and "idRef" in attrs:
            metadata = {key: attrs[key] for key in ("scanTime", "spotID") if key in attrs}
            if metadata:
                self.index_metadata[self.index_kind, attrs["idRef"]] = metadata
        elif len(path) <= len(SOURCE_FILE) + 1:
            self.formats.read(path, attrs)

    def end(self, _name):
        """Leave the current element."""
        self.path.pop()

    def text(self, _value):
        """Ignore text while collecting IDs."""

    def validate(self):
        """Report any duplicate IDs if the file needs rewriting."""
        if self.changes and self.duplicates:
            raise ValueError(f"Duplicate spectrum ID after normalization: {min(self.duplicates)}")


class IndexedOutput(TextIOBase):
    """Write UTF-8 text while tracking byte offsets and the mzML SHA-1."""

    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha1()  # SHA-1 is required by the indexedmzML schema.

    def write(self, text):
        data = text.encode("utf-8")
        self.stream.write(data)
        self.digest.update(data)
        return len(text)

    def flush(self):
        self.stream.flush()


class MzmlWriter:
    """Rewrite spectrum IDs and references and regenerate the index if present."""

    def __init__(self, output, ids):
        self.output = output
        self.xml = XMLGenerator(output, encoding="utf-8")
        self.ids = ids
        self.path = []
        self.indexed = False
        self.offsets = {"spectrum": [], "chromatogram": []}
        self.pending_id = None

    def start(self, name, attrs):
        """Write an opening tag and track any spectrum or chromatogram offset."""
        tag = local_name(name)
        self.path.append(tag)
        if len(self.path) == 1:
            self.indexed = tag == "indexedmzML"
        if self.skipping_footer():
            return

        path = tuple(self.path[1:] if self.indexed else self.path)
        if self.indexed and path == ("mzML",):
            self.output.write("\n  ")
        if path[:-1] == SPECTRUM and tag not in PARAMETERS:
            self.write_original_id()

        if self.indexed and path in {SPECTRUM, CHROMATOGRAM}:
            self.offsets[tag].append((attrs["id"], self.output.stream.tell()))

        if path == SPECTRUM:
            original = attrs["id"]
            if original in self.ids.changes:
                self.pending_id = (qualify(name, "userParam"), original)
                attrs["id"] = self.ids.changes[original]

        if "spectrumRef" in attrs:
            reference = attrs["spectrumRef"]
            attrs["spectrumRef"] = self.ids.changes.get(reference, reference)

        self.xml.startElement(name, attrs)

    def end(self, name):
        """Write a closing tag, with metadata or the index footer as needed."""
        if not self.skipping_footer():
            path = tuple(self.path[1:] if self.indexed else self.path)
            if path == SPECTRUM:
                self.write_original_id()
            indexed_root = self.indexed and len(self.path) == 1
            if indexed_root:
                self.write_index(name)
                # MSFragger expects the closing tag on its own final line.
                self.output.write("\n")
            self.xml.endElement(name)
            if indexed_root:
                self.output.write("\n")
        self.path.pop()

    def text(self, value):
        """Pass XML character data through without decoding the peak arrays."""
        if self.indexed and len(self.path) == 1 and value.isspace():
            return
        if not self.skipping_footer():
            self.xml.characters(value)

    def skipping_footer(self):
        """Identify elements belonging to the input index footer."""
        return self.indexed and len(self.path) > 1 and self.path[1] != "mzML"

    def comment(self, value):
        """Preserve XML comments in the mzML payload."""
        if not self.skipping_footer():
            self.output.write(f"<!--{value}-->")

    def write_original_id(self):
        """Write a spectrum userParam before the first structural child."""
        if self.pending_id is None:
            return
        name, original = self.pending_id
        self.write_element(name, {"name": "original spectrum ID", "value": original})
        self.pending_id = None

    def write_element(self, name, attrs, value=""):
        """Write a complete XML element."""
        self.xml.startElement(name, attrs)
        self.xml.characters(value)
        self.xml.endElement(name)

    def write_index(self, name):
        """Write an indented index footer and record its byte offset and checksum."""
        indexes = {kind: entries for kind, entries in self.offsets.items() if entries}
        self.output.write("\n  ")
        index_offset = self.output.stream.tell()
        index_list = qualify(name, "indexList")
        index = qualify(name, "index")
        offset = qualify(name, "offset")
        self.xml.startElement(index_list, {"count": str(len(indexes))})
        for kind, entries in indexes.items():
            self.output.write("\n    ")
            self.xml.startElement(index, {"name": kind})
            for original, position in entries:
                identifier = original
                if kind == "spectrum":
                    identifier = self.ids.changes.get(original, original)
                metadata = self.ids.index_metadata.get((kind, original), {})
                self.output.write("\n      ")
                self.write_element(offset, {"idRef": identifier, **metadata}, str(position))
            self.output.write("\n    ")
            self.xml.endElement(index)
        self.output.write("\n  ")
        self.xml.endElement(index_list)
        self.output.write("\n  ")
        self.write_element(qualify(name, "indexListOffset"), {}, str(index_offset))
        self.output.write("\n  ")
        checksum = qualify(name, "fileChecksum")
        self.xml.startElement(checksum, {})
        self.xml.characters(self.output.digest.hexdigest())
        self.xml.endElement(checksum)


def qualify(name, tag):
    """Write a new element with the same namespace prefix as its neighbor."""
    prefix, separator, _ = name.rpartition(":")
    return prefix + separator + tag


def normalize(source, destination):
    """Write normalized mzML, or copy the original bytes when no IDs change."""
    ids = SpectrumIds()
    parse_mzml(source, ids)
    ids.validate()
    if not ids.changes:
        shutil.copyfile(source, destination)
        return

    with destination.open("wb") as stream, IndexedOutput(stream) as output:
        writer = MzmlWriter(output, ids)
        writer.xml.startDocument()
        parse_mzml(source, writer)
        writer.xml.endDocument()


def main():
    """Run the normalizer from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.destination.resolve():
        parser.error("Source and destination must be different files")
    try:
        normalize(args.source, args.destination)
    except (expat.ExpatError, KeyError, OSError, ValueError) as error:
        parser.exit(1, f"{args.source}: {error}\n")


if __name__ == "__main__":
    main()
