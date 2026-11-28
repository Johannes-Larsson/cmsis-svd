from cmsis_svd import SVDParser
from cmsis_svd.parser import SVDParserValidationError
import difflib
import os
import unittest
import tempfile
from lxml import etree

THIS_DIR = os.path.dirname(__file__)
#DATA_DIR = os.path.join(THIS_DIR, "data")
DATA_DIR = os.path.join(THIS_DIR, "..", "..", "cmsis-svd-data", "data")


def make_svd_xml_serializer_tests(svd_file):
    def test_example_file_correct():
        """Verify that the example file is correct to begin with"""
        infile = os.path.join(DATA_DIR, svd_file)
        parser = SVDParser.for_xml_file(infile)
        parser.get_device(xml_validation=True)

    def test_reserialized_is_correct():
        """
        Parse and reserialize the file, verify the result is correct
        
        If the input file itself is empty or fails schema validation, skip it.
        We don't guarantee output is correct if the input is not.
        """
        infile = svd_file
        try:
            parser = SVDParser.for_xml_file(infile)
            device = parser.get_device(xml_validation=True)

        except SVDParserValidationError:
            raise unittest.SkipTest(f"{svd_file} is not valid")
        except etree.XMLSyntaxError:
            raise unittest.SkipTest(f"{svd_file} is empty")

        outdir = tempfile.gettempdir()
        outfile = os.path.join(outdir, os.path.basename(svd_file))
        device.to_xml_file(outfile)

        parser2 = SVDParser.for_xml_file(outfile)
        parser2.get_device(xml_validation=True)

    def canon_xml(path):
        """Return a normalized, line-per-element view of an XML file for diffing.

        Parses the file at `path`, removes comments, strips surrounding whitespace
        from text and tails, and canonicalizes attribute order and quoting. The
        result is then pretty-printed so each element sits on its own line.

        Returns a list of lines (with trailing newlines), suitable for passing to
        `difflib.unified_diff`. The output is meant for comparison and display, not
        as strict canonical XML.
        """
        parser = etree.XMLParser(remove_comments=True, remove_blank_text=True)
        root = etree.parse(path, parser).getroot()
        for el in root.iter():
            if el.text:
                el.text = el.text.strip() or None
            if el.tail:
                el.tail = el.tail.strip() or None
        # sort attributes by round-tripping through c14n, then pretty-print for line structure
        canonical = etree.tostring(root, method="c14n")
        reparsed = etree.fromstring(canonical, etree.XMLParser(remove_blank_text=True))
        pretty = etree.tostring(reparsed, pretty_print=True).decode("utf-8")
        return pretty.splitlines(keepends=True)

    def test_output_equivalent():
        """
        Parse and reserialize the example file, check that they are equivalent
        
        This will fail due to things like
        - number formatting (how many bits, upper/lower case in hex numbers)
        - properties like resetMask being inherited down to fields instead of stayin at the device
        - always converting field bits to bitOffset+bitWidth even if input is lsb+msb or bitRange
        """
        infile = os.path.join(DATA_DIR, svd_file)
        parser = SVDParser.for_xml_file(infile)
        device = parser.get_device()

        outdir = tempfile.gettempdir()
        outfile = os.path.join(outdir, svd_file)
        device.to_xml_file(outfile)

        in_contents = canon_xml(infile)
        out_contents = canon_xml(outfile)

        diff = difflib.unified_diff(in_contents, out_contents, fromfile=infile, tofile=outfile)
        diff_file = os.path.join(THIS_DIR, svd_file + ".diff")

        #if diff:
        #    with open(diff_file, "w") as f:
        #        f.write("".join(diff))

        assert not diff, f"Diff written to {diff_file}"

    mcu = (os.path.basename(svd_file).replace('.svd', '').replace('_svd', '')
           .replace('.', '-').lower())
    vendor = os.path.split(os.path.dirname(svd_file))[-1].lower()

    test_reserialized_is_correct.__name__ = f'test_reserialized_correct_{vendor}_{mcu}'
    test_output_equivalent.__name__ = f'test_output_equivalent_{vendor}_{mcu}'

    return [
        test_reserialized_is_correct,
        #test_output_equivalent
    ]


for dirpath, _dirnames, filenames in os.walk(DATA_DIR):
    for filename in (f for f in filenames if f.endswith('.svd')):
        svd_path = os.path.join(dirpath, filename)
        tests = make_svd_xml_serializer_tests(svd_path)
        for test in tests:
            globals()[test.__name__] = test