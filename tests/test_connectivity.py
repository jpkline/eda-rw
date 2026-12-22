import tempfile
import unittest
from pathlib import Path

from edarw.eda.kicad.schema import (
    GlobalLabel, HierarchicalLabel, Junction, KiCadSchema, Label,
    Symbol, SymbolLib, Wire,
)


class ConnectivityTests(unittest.TestCase):
    def schema(self, wires=(), labels=(), globals=(), hierarchical=(), symbols=(), junctions=()):
        schema = KiCadSchema.__new__(KiCadSchema)
        schema._wires = list(wires)
        schema._labels = list(labels)
        schema._global_labels = list(globals)
        schema._hierarchical_labels = list(hierarchical)
        schema._symbols = list(symbols)
        schema._junctions = list(junctions)
        return schema

    def test_matching_label_types_join_disconnected_wires(self):
        wires = [Wire(0, (0, 0), (1, 0)), Wire(1, (3, 0), (4, 0)), Wire(2, (6, 0), (7, 0))]
        labels = [Label('SIGNAL', 0, 0), GlobalLabel('SIGNAL', 3, 0), HierarchicalLabel('SIGNAL', 6, 0)]
        schema = self.schema(wires, labels[:1], labels[1:2], labels[2:])
        schema._make_netlist()
        self.assertIs(wires[0].net, wires[1].net)
        self.assertIs(wires[1].net, wires[2].net)
        self.assertEqual(wires[0].net.id, 'SIGNAL')

    def test_ground_symbol_and_repeated_labels_join(self):
        lib = SymbolLib('Simulation_SPICE:0')
        lib.add_pin(1, 'GND', 0, 0)
        ground = Symbol(lib, 0, 0, 0, 1, reference='#GND', value='0')
        wires = [Wire(0, (0, 0), (1, 0)), Wire(1, (3, 0), (4, 0))]
        labels = [HierarchicalLabel('GND', 1, 0), HierarchicalLabel('GND', 3, 0)]
        self.schema(wires, hierarchical=labels, symbols=[ground])._make_netlist()
        self.assertIs(wires[0].net, wires[1].net)
        self.assertEqual(wires[1].net.id, 0)

    def test_pin_at_endpoint_with_roundoff_is_connected(self):
        lib = SymbolLib('test')
        lib.add_pin(1, 'pin', 0, -7.62)
        symbol = Symbol(lib, 234.95, 39.37, 0, 1, reference='U1')
        wire = Wire(0, (234.95, 46.99), (234.95, 48.26))
        self.schema([wire], symbols=[symbol])._make_netlist()
        self.assertIs(symbol.first_pin.net, wire.net)

    def test_crossings_only_join_at_junction(self):
        for with_junction in (False, True):
            wires = [Wire(0, (-1, 0), (1, 0)), Wire(1, (0, -1), (0, 1))]
            self.schema(wires, junctions=[Junction(0, 0)] if with_junction else [])._make_netlist()
            self.assertEqual(wires[0].net is wires[1].net, with_junction)

    def test_mirror_x_flips_vertical_coordinate(self):
        lib = SymbolLib('test')
        lib.add_pin(1, 'pin', -3, 2)
        symbol = Symbol(lib, 10, 20, 0, 1, mirror='x')
        pin = symbol.first_pin
        self.assertEqual((pin.x, pin.y), (7, 22))

    def test_parse_repeated_hierarchical_labels_with_angles(self):
        schematic = """(kicad_sch (version 20250114) (generator eeschema)
          (uuid \"a\") (paper \"A4\") (lib_symbols)
          (wire (pts (xy 0 0) (xy 1 0)))
          (wire (pts (xy 3 0) (xy 4 0)))
          (hierarchical_label \"VI\" (shape input) (at 0 0 0))
          (hierarchical_label \"VI\" (shape input) (at 3 0 180)))"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.kicad_sch'
            path.write_text(schematic)
            schema = KiCadSchema(path)
        wires = list(schema.wires)
        self.assertIs(wires[0].net, wires[1].net)
        self.assertEqual(wires[0].net.id, 'VI')

    def test_independent_schematic_reads_reset_net_ids(self):
        for _ in range(2):
            label = Label('VI', 0, 0)
            wire = Wire(0, (0, 0), (1, 0))
            self.schema([wire], [label])._make_netlist()
            self.assertEqual(wire.net.id, 'VI')

if __name__ == '__main__':
    unittest.main()
