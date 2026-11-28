"""
Tests for the filament data layer: metadata parsing, batch updates,
low-stock detection, undo/redo snapshots and image naming.

These tests run headless (no tkinter required) by pointing FDM_DIR at a
temporary directory.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import src.data.filament_manager as fmm
from src.utils.undo_manager import UndoManager
from src.utils.image_manager import _filament_base_name

SAMPLE_XML = """<?xml version='1.0' encoding='utf-8'?>
<fdmmaterial xmlns="http://www.ultimaker.com/material" version="1.3">
  <metadata>
    <name>
      <brand>TestBrand</brand>
      <material>PLA</material>
      <color>Black</color>
    </name>
    <color_code>#000000</color_code>
    <description>Test filament</description>
  </metadata>
  <properties>
    <diameter>1.75</diameter>
    <density>1.24</density>
    <weight>1000</weight>
  </properties>
  <usage>
    <initial_quantity>1000.0</initial_quantity>
    <used_quantity>300.0</used_quantity>
    <cost_per_kg>24.0</cost_per_kg>
    <last_used>2025-06-13 18:25</last_used>
  </usage>
  <settings>
    <setting key="print temperature">210.0</setting>
    <setting key="heated bed temperature">60.0</setting>
  </settings>
</fdmmaterial>
"""


@pytest.fixture()
def manager(tmp_path, monkeypatch):
    """A FilamentManager bound to a temp dir containing one sample file."""
    monkeypatch.setattr(fmm, 'FDM_DIR', str(tmp_path))
    (tmp_path / 'sample.xml.fdm_material').write_text(SAMPLE_XML, encoding='utf-8')
    return fmm.FilamentManager()


def test_metadata_parsing(manager):
    meta = manager.get_filament_metadata('sample.xml.fdm_material')
    assert meta['brand'] == 'TestBrand'
    assert meta['material'] == 'PLA'
    assert meta['remaining_quantity'] == 700.0
    assert meta['cost_per_kg'] == 24.0


def test_full_parse_namespaced(manager):
    data = manager.get_filament('sample.xml.fdm_material')
    assert data['brand'] == 'TestBrand'
    assert data['settings']['print temperature'] == '210.0'
    assert data['remaining_quantity'] == 700.0
    assert 'print temperature' in data['slicer_settings']


def test_save_and_roundtrip(manager):
    filename = manager.save_filament({
        'brand': 'NewBrand', 'material': 'PETG', 'color': 'Blue',
        'density': 1.27, 'initial_quantity': 750, 'used_quantity': 100,
        'cost_per_kg': 30.0, 'vendor': 'Shop'})
    assert filename and filename.endswith('.fdm_material')
    meta = manager.get_filament_metadata(filename)
    assert meta['brand'] == 'NewBrand'
    assert meta['remaining_quantity'] == 650.0
    assert meta['vendor'] == 'Shop'


def test_batch_update(manager):
    updated, errors = manager.batch_update(
        ['sample.xml.fdm_material'], {'vendor': 'MegaShop', 'used_quantity': 900})
    assert updated == 1 and not errors
    meta = manager.get_filament_metadata('sample.xml.fdm_material')
    assert meta['vendor'] == 'MegaShop'
    assert meta['remaining_quantity'] == 100.0


def test_low_stock(manager):
    # 700/1000 = 70% remaining, so NOT low at 50% threshold
    assert 'sample.xml.fdm_material' not in manager.get_low_stock(50.0)
    assert 'sample.xml.fdm_material' in manager.get_low_stock(80.0)


def test_undo_delete_and_restore(manager):
    um = UndoManager(manager)
    snapshot = manager.get_file_bytes('sample.xml.fdm_material')
    um.record({'type': 'delete', 'filename': 'sample.xml.fdm_material',
               'before': snapshot})
    assert manager.delete_filament('sample.xml.fdm_material')
    assert not manager.get_all_filaments()
    assert um.undo() is not None
    assert manager.get_filament_metadata('sample.xml.fdm_material') is not None
    assert um.redo() is not None
    assert not manager.get_all_filaments()


def test_undo_batch(manager):
    um = UndoManager(manager)
    before = manager.get_file_bytes('sample.xml.fdm_material')
    manager.batch_update(['sample.xml.fdm_material'], {'color': 'Red'})
    um.record({'type': 'batch',
               'files': [('sample.xml.fdm_material', before)],
               'updates': {'color': 'Red'}})
    assert manager.get_filament_metadata('sample.xml.fdm_material')['color'] == 'Red'
    um.undo()
    assert manager.get_filament_metadata('sample.xml.fdm_material')['color'] == 'Black'


def test_search_index(manager):
    results = manager.search_filaments('TestBrand')
    assert 'sample.xml.fdm_material' in results
    manager.delete_filament('sample.xml.fdm_material')
    assert 'sample.xml.fdm_material' not in manager.search_filaments('TestBrand')


def test_image_base_name():
    assert _filament_base_name('brand_pla_red.xml.fdm_material') == 'brand_pla_red'
    assert _filament_base_name('my filament.xml') == 'my_filament'
