import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime
import logging
from typing import Dict, Any, Tuple, List, Set, Optional
import zipfile
from collections import defaultdict, OrderedDict
import threading

from ..config import FDM_DIR
from ..utils.error_logger import ErrorLogger

# XML namespace used by .fdm_material files (Cura/Ultimaker format)
FDM_NAMESPACE = "http://www.ultimaker.com/material"
ET.register_namespace('', FDM_NAMESPACE)

# Scalar fields parsed for every filament during metadata load.
# Maps a metadata key to the tag searched inside the raw file text.
_METADATA_FIELDS = {
    'brand': 'brand',
    'material': 'material',
    'color': 'color',
    'label': 'label',
    'color_code': 'color_code',
    'description': 'description',
    'diameter': 'diameter',
    'density': 'density',
    'weight': 'weight',
    'initial_quantity': 'initial_quantity',
    'used_quantity': 'used_quantity',
    'cost_per_kg': 'cost_per_kg',
    'last_used': 'last_used',
    'image': 'image',
    'vendor': 'vendor',
}

_NUMERIC_FIELDS = {'diameter', 'density', 'weight', 'initial_quantity',
                   'used_quantity', 'cost_per_kg'}


def _local_name(tag: str) -> str:
    """Return the local part of a possibly namespaced XML tag."""
    return tag.rsplit('}', 1)[-1] if '}' in tag else tag


def _find_child(element: ET.Element, name: str) -> Optional[ET.Element]:
    """Find a direct child element by local tag name, ignoring namespaces."""
    for child in element:
        if _local_name(child.tag) == name:
            return child
    return None


def _extract_tag(text: str, tag: str) -> Optional[str]:
    """Extract the text content of the first <tag>...</tag> occurrence."""
    match = re.search(rf'<{tag}[^>]*>(.*?)</{tag}>', text, re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else None


def _to_float(value: Any, default: float = 0.0) -> float:
    """Safely convert a value to float."""
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


class SearchIndex:
    """
    Handles efficient text search across filament properties.
    
    This class provides full-text search capabilities over filament metadata.
    It indexes specific fields of filament data to enable fast text-based searching.
    
    Attributes:
        term_index: Dictionary mapping search terms to sets of filenames.
        fields: List of filament data fields to index for searching.
    """
    
    def __init__(self):
        self.term_index = defaultdict(set)  # term -> set of filenames
        self.fields = ['material', 'brand', 'color', 'name']
    
    def index_filament(self, filename: str, data: Dict[str, Any]) -> None:
        """
        Index a filament's data for searching.
        
        Extracts text from specified fields of the filament data and adds them
        to the search index.
        
        Args:
            filename: Name of the file containing the filament data.
            data: Dictionary containing the filament's data with fields to index.
        """
        for field in self.fields:
            if field in data and data[field]:
                text = str(data[field]).lower()
                # Split into words and index each one
                for word in text.split():
                    # Remove any non-alphanumeric characters
                    word = ''.join(c for c in word if c.isalnum())
                    if word:  # Only index non-empty words
                        self.term_index[word].add(filename)

    def unindex_filament(self, filename: str, data: Dict[str, Any]) -> None:
        """
        Remove a filament's terms from the search index.
        
        Args:
            filename: Name of the file being removed.
            data: The filament data whose terms should be removed.
        """
        for field in self.fields:
            if field in data and data[field]:
                text = str(data[field]).lower()
                for word in text.split():
                    word = ''.join(c for c in word if c.isalnum())
                    if word and word in self.term_index:
                        self.term_index[word].discard(filename)
                        if not self.term_index[word]:
                            del self.term_index[word]
    
    def search(self, query: str) -> Set[str]:
        """
        Search for filaments matching the query.
        
        Performs an AND search across all indexed terms in the query.
        
        Args:
            query: Search string containing one or more space-separated terms.
            
        Returns:
            Set of filenames that match all search terms.
        """
        terms = query.lower().split()
        if not terms:
            return set()
        
        # Start with all filenames for first term
        results = self.term_index.get(terms[0], set()).copy()
        
        # Intersect with results for other terms (AND search)
        for term in terms[1:]:
            term_results = self.term_index.get(term, set())
            if not term_results:  # If any term has no matches, return empty
                return set()
            results.intersection_update(term_results)
        
        return results


class FilamentManager:
    """
    Handles loading, parsing, and managing filament data with lazy loading and caching.
    
    This class is responsible for all filament data operations including:
    - Loading and parsing filament data from XML files
    - Caching frequently accessed data for performance
    - Searching and filtering filaments
    - Batch updates and low-stock inventory queries
    - Importing/exporting filament profiles
    
    Attributes:
        logger: Logger instance for recording operations and errors.
        filament_metadata: Dictionary mapping filenames to basic metadata.
        filament_cache: LRU cache of fully parsed filament data.
        search_index: SearchIndex instance for text search.
        cache_size: Maximum number of filaments to keep in memory.
        data_version: Monotonic counter incremented on every data mutation.
    """
    
    def __init__(self, cache_size: int = 200):
        """
        Initialize the FilamentManager with an optional cache size.
        
        Args:
            cache_size: Maximum number of fully parsed filaments to cache in memory.
        """
        self.logger = logging.getLogger(__name__)
        self.filament_metadata: Dict[str, Dict[str, Any]] = {}  # filename -> basic metadata
        self.filament_cache: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()  # LRU cache
        self._cache_mtimes: Dict[str, float] = {}               # filename -> cached mtime
        self.search_index = SearchIndex()
        self.cache_size = cache_size
        self.data_version = 0  # incremented on every mutation; used for UI cache invalidation
        self._lock = threading.RLock()  # For thread safety
        self._load_metadata()  # Fast initial load of just metadata

    def _bump_version(self) -> None:
        """Increment the data version to invalidate derived caches."""
        self.data_version += 1

    def _load_metadata(self) -> Tuple[int, int]:
        """
        Load metadata for all filament files in the FDM directory.
        
        This method is called during initialization and loads only the metadata
        for faster startup. Full filament data is loaded on demand.
        
        Returns:
            Tuple containing (number of successfully loaded filaments,
                            number of corrupted files)
        """
        with self._lock:
            if not os.path.exists(FDM_DIR):
                os.makedirs(FDM_DIR, exist_ok=True)
                self.logger.warning(f"FDM directory created at: {FDM_DIR}. No profiles loaded.")
                return 0, 0

            self.filament_metadata = {}
            self.filament_cache.clear()
            self._cache_mtimes.clear()
            corrupted_files = []
            filenames = [f for f in os.listdir(FDM_DIR) 
                        if f.lower().endswith('.fdm_material') or f.lower().endswith('.xml')]
            
            self.logger.info(f"Found {len(filenames)} filament files in {FDM_DIR}.")

            for filename in filenames:
                filepath = os.path.join(FDM_DIR, filename)
                metadata = self._parse_metadata(filepath, filename)

                if metadata:
                    old = self.filament_metadata.get(filename)
                    if old:
                        self.search_index.unindex_filament(filename, old)
                    self.filament_metadata[filename] = metadata
                    # Index for search
                    self.search_index.index_filament(filename, metadata)
                else:
                    corrupted_files.append((filename, "Failed to parse metadata"))

            loaded_count = len(self.filament_metadata)
            corrupted_count = len(corrupted_files)
            self.logger.info(f"Loaded metadata for {loaded_count} filaments. Corrupted: {corrupted_count}.")
            return loaded_count, corrupted_count
    
    def _parse_metadata(self, filepath: str, filename: str) -> Optional[Dict[str, Any]]:
        """Parse just the metadata from a filament file.
        
        Filament files are small (a few KB), so the whole file is read once and
        scalar fields are extracted with regexes. This handles both the
        Cura/Ultimaker ``fdmmaterial`` schema and files previously written by
        this application, regardless of XML namespaces.
        
        Args:
            filepath: Full path to the filament file
            filename: Just the filename (without path)
            
        Returns:
            Dictionary with metadata or None if parsing failed
        """
        try:
            metadata: Dict[str, Any] = {
                'filename': filename,
                'path': filepath,
                'last_modified': os.path.getmtime(filepath)
            }
            
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
            except Exception as e:
                self.logger.warning(f"Error reading file {filename}: {e}")
                return metadata
            
            if not content.strip():
                self.logger.warning(f"Empty file: {filename}")
                return metadata
            
            # Extract scalar fields
            for key, tag in _METADATA_FIELDS.items():
                value = _extract_tag(content, tag)
                if value is not None:
                    if key in _NUMERIC_FIELDS:
                        metadata[key] = _to_float(value, 1.75 if key == 'diameter' else 0.0)
                    else:
                        metadata[key] = value
            
            metadata.setdefault('brand', '')
            metadata.setdefault('material', '')
            metadata.setdefault('color', '')
            metadata.setdefault('diameter', 1.75)
            
            # Compute remaining quantity from usage data when available
            initial = _to_float(metadata.get('initial_quantity'), 0.0)
            used = _to_float(metadata.get('used_quantity'), 0.0)
            if 'initial_quantity' in metadata or 'used_quantity' in metadata:
                metadata['remaining_quantity'] = max(initial - used, 0.0)
            elif 'weight' in metadata:
                # Spools that only declare their net weight are considered full
                metadata['remaining_quantity'] = _to_float(metadata.get('weight'), 0.0)
                metadata.setdefault('initial_quantity', metadata['remaining_quantity'])
                metadata.setdefault('used_quantity', 0.0)
            
            return metadata
            
        except Exception as e:
            self.logger.error(f"Unexpected error parsing {filename}: {e}", exc_info=True)
            return None

    def get_filament(self, filename: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a filament's full data, loading it if not in cache.
        
        Implements lazy loading of filament data with LRU caching. Cached
        entries are invalidated automatically when the file on disk changes.
        
        Args:
            filename: Name of the filament file to retrieve.
            
        Returns:
            Dictionary containing the filament's data, or None if not found.
        """
        with self._lock:
            filepath = os.path.join(FDM_DIR, filename)
            
            # Check if we have the full data in cache (and it is still fresh)
            if filename in self.filament_cache:
                try:
                    current_mtime = os.path.getmtime(filepath)
                except OSError:
                    current_mtime = None
                if current_mtime is not None and current_mtime == self._cache_mtimes.get(filename):
                    self.filament_cache.move_to_end(filename)
                    return self.filament_cache[filename]
                # Stale cache entry
                del self.filament_cache[filename]
                self._cache_mtimes.pop(filename, None)
            
            # Check if we have metadata for this file
            if filename not in self.filament_metadata:
                return None
                
            # Load the full data
            try:
                tree = ET.parse(filepath)
                root = tree.getroot()
                
                # Parse the full data
                data = self._parse_filament_data(root, filename, filepath)
                if data:
                    # Merge in metadata fields already computed
                    data.update({k: v for k, v in self.filament_metadata[filename].items()
                                 if k not in data or data[k] in ('', None)})
                    # Add to cache (with LRU eviction)
                    if len(self.filament_cache) >= self.cache_size:
                        evicted, _ = self.filament_cache.popitem(last=False)
                        self._cache_mtimes.pop(evicted, None)
                    self.filament_cache[filename] = data
                    self._cache_mtimes[filename] = os.path.getmtime(filepath)
                    return data
            except Exception as e:
                ErrorLogger.log_error(e, {"context": f"Error loading filament {filename}", "filepath": filepath})
            
            return None
    
    def get_all_filaments(self) -> Dict[str, Dict[str, Any]]:
        """
        Retrieve metadata for all available filaments.
        
        This is a fast operation as it only returns pre-loaded metadata.
        
        Returns:
            Dictionary mapping filenames to filament metadata dictionaries.
        """
        return self.filament_metadata.copy()
    
    def get_filament_metadata(self, filename: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve metadata for a specific filament by filename.
        
        Args:
            filename: Name of the filament file.
            
        Returns:
            Metadata dictionary if found, None otherwise.
        """
        return self.filament_metadata.get(filename)
    
    def search_filaments(self, query: str) -> Dict[str, Dict[str, Any]]:
        """
        Search for filaments matching the given query string.
        
        Performs a case-insensitive search across indexed filament fields.
        
        Args:
            query: Search string to match against filament properties.
            
        Returns:
            Dictionary of {filename: metadata} for matching filaments.
            Returns all filaments if query is empty or whitespace.
        """
        if not query.strip():
            return self.get_all_filaments()
            
        matching_filenames = self.search_index.search(query)
        return {fname: self.filament_metadata[fname] for fname in matching_filenames 
                if fname in self.filament_metadata}
    
    def _parse_filament_data(self, root: ET.Element, filename: str, filepath: str) -> Dict[str, Any]:
        """
        Parse the full filament data from an XML element.
        
        Extracts detailed information including metadata, properties, usage and
        settings. Matching is done on local tag names so namespaced documents
        (Cura .fdm_material) and legacy app-saved files are both supported.
        
        Args:
            root: Root XML element of the filament data.
            filename: Name of the source file.
            filepath: Full path to the source file.
            
        Returns:
            Dictionary containing the parsed filament data.
        """
        data: Dict[str, Any] = {
            'filename': filename,
            'path': filepath,
            'settings': {}
        }
        
        def get_text(element, default=''):
            """Safely extract text from an XML element."""
            return element.text.strip() if element is not None and element.text else default
        
        # Parse metadata section
        metadata = _find_child(root, 'metadata')
        if metadata is not None:
            name = _find_child(metadata, 'name')
            if name is not None:
                for part in name:
                    tag = _local_name(part.tag)
                    if tag in ('brand', 'material', 'color', 'label'):
                        data[tag] = get_text(part)
            for tag in ('color_code', 'description', 'image', 'vendor'):
                elem = _find_child(metadata, tag)
                if elem is not None:
                    data[tag] = get_text(elem)
        
        # Top-level <name> (legacy app-saved files)
        top_name = _find_child(root, 'name')
        if top_name is not None:
            for part in top_name:
                tag = _local_name(part.tag)
                if tag in ('brand', 'material', 'color', 'label'):
                    data[tag] = get_text(part)
        
        # Properties section
        properties = _find_child(root, 'properties')
        if properties is not None:
            for prop in properties:
                tag = _local_name(prop.tag)
                if tag in ('diameter', 'density', 'weight'):
                    data[tag] = _to_float(get_text(prop), 1.75 if tag == 'diameter' else 0.0)
        
        # Usage section
        usage = _find_child(root, 'usage')
        if usage is not None:
            for elem in usage:
                tag = _local_name(elem.tag)
                if tag in ('initial_quantity', 'used_quantity', 'cost_per_kg'):
                    data[tag] = _to_float(get_text(elem), 0.0)
                elif tag in ('last_used', 'currency', 'purchase_url'):
                    data[tag] = get_text(elem)
            initial = _to_float(data.get('initial_quantity'), 0.0)
            used = _to_float(data.get('used_quantity'), 0.0)
            data['remaining_quantity'] = max(initial - used, 0.0)
        
        # Custom section (extra fields written by this application)
        custom = _find_child(root, 'custom')
        if custom is not None:
            for field in custom:
                if _local_name(field.tag) == 'field' and field.get('name'):
                    data[field.get('name')] = get_text(field)
        
        # Settings section: <setting key="...">value</setting>
        settings = _find_child(root, 'settings')
        if settings is not None:
            slicer_lines = []
            for setting in settings.iter():
                if _local_name(setting.tag) == 'setting' and setting.get('key'):
                    key = setting.get('key')
                    value = get_text(setting)
                    data['settings'][key] = value
                    slicer_lines.append(f"{key}: {value}")
                elif _local_name(setting.tag) == 'note':
                    slicer_lines.append(get_text(setting))
            if slicer_lines:
                data['slicer_settings'] = "\n".join(slicer_lines)
        
        return data

    def save_filament(self, data: Dict[str, Any], original_filename: str = None) -> Optional[str]:
        """
        Saves a filament profile to an XML file in fdm_material format.
        
        Args:
            data: Dictionary containing the filament's data.
            original_filename: Filename of the filament being updated.
                If None, a new unique filename is generated.
                
        Returns:
            The filename the filament was saved under.
        """
        with self._lock:
            try:
                root = ET.Element("fdmmaterial", {
                    "xmlns": FDM_NAMESPACE,
                    "version": "1.3"
                })

                # Helper to create sub-elements
                def create_sub_element(parent, tag, text):
                    sub = ET.SubElement(parent, tag)
                    sub.text = str(text)
                    return sub

                # Metadata / name section
                metadata = ET.SubElement(root, "metadata")
                name_elem = ET.SubElement(metadata, "name")
                create_sub_element(name_elem, "brand", data.get('brand', ''))
                create_sub_element(name_elem, "material", data.get('material', ''))
                create_sub_element(name_elem, "color", data.get('color', ''))
                create_sub_element(name_elem, "label", data.get('label') or 
                                 f"{data.get('color', '')} {data.get('material', '')}".strip())
                
                if data.get('color_code'):
                    create_sub_element(metadata, "color_code", data['color_code'])
                create_sub_element(metadata, "description", data.get('description', ''))
                if data.get('image'):
                    create_sub_element(metadata, "image", data['image'])
                if data.get('vendor'):
                    create_sub_element(metadata, "vendor", data['vendor'])

                # Properties
                props = ET.SubElement(root, "properties")
                create_sub_element(props, "diameter", data.get('diameter', '1.75'))
                create_sub_element(props, "density", data.get('density', ''))
                initial_qty = data.get('initial_quantity', data.get('initial_weight', ''))
                create_sub_element(props, "weight", data.get('weight', initial_qty or ''))

                # Usage
                usage = ET.SubElement(root, "usage")
                create_sub_element(usage, "initial_quantity", initial_qty or '')
                used_qty = data.get('used_quantity')
                if used_qty is None and data.get('remaining_weight') is not None:
                    used_qty = _to_float(initial_qty) - _to_float(data.get('remaining_weight'))
                create_sub_element(usage, "used_quantity", used_qty if used_qty is not None else '')
                create_sub_element(usage, "cost_per_kg", data.get('cost_per_kg', data.get('price', '')))
                create_sub_element(usage, "last_used", data.get('last_used') or datetime.now().strftime("%Y-%m-%d %H:%M"))

                # Extra fields go under <custom> so they round-trip cleanly
                standard_keys = {
                    'brand', 'material', 'color', 'label', 'color_code', 'description',
                    'image', 'vendor', 'diameter', 'density', 'weight', 'initial_quantity',
                    'initial_weight', 'remaining_weight', 'used_quantity', 'cost_per_kg',
                    'price', 'last_used', 'slicer_settings', 'filename', 'path',
                    'original_filename', 'settings'
                }
                custom = ET.SubElement(root, "custom")
                for key, value in data.items():
                    if key not in standard_keys and value not in (None, ''):
                        field = ET.SubElement(custom, "field", name=str(key))
                        field.text = str(value)

                # Settings
                slicer = data.get('slicer_settings')
                if slicer:
                    settings = ET.SubElement(root, "settings")
                    if isinstance(slicer, dict):
                        for key, value in slicer.items():
                            create_sub_element(settings, "setting", value).set('key', str(key))
                    else:
                        create_sub_element(settings, "note", slicer)

                # Determine filename if not provided
                if not original_filename:
                    brand = data.get('brand', 'unknown').replace(' ', '_').lower()
                    material = data.get('material', 'unknown').replace(' ', '_').lower()
                    color = data.get('color', 'unknown').replace(' ', '_').lower()
                    
                    # Create a base filename
                    base_name = f"{brand}_{material}_{color}"
                    
                    # Clean up the filename
                    filename = "".join(c if c.isalnum() or c in '_-.' else '_' for c in base_name)
                    filename = filename.strip('_') + ".xml.fdm_material"
                    
                    # Ensure the filename is unique
                    counter = 1
                    base = filename[:-len(".xml.fdm_material")]
                    while os.path.exists(os.path.join(FDM_DIR, filename)):
                        filename = f"{base}_{counter}.xml.fdm_material"
                        counter += 1
                else:
                    filename = original_filename
                    if not filename.endswith('.fdm_material') and not filename.endswith('.xml'):
                        filename += '.xml.fdm_material'
                    
                    # If we're overwriting, remove from cache
                    if filename in self.filament_cache:
                        del self.filament_cache[filename]
                        self._cache_mtimes.pop(filename, None)

                filepath = os.path.join(FDM_DIR, filename)

                # Write to file
                tree = ET.ElementTree(root)
                ET.indent(tree, space="  ", level=0)  # for pretty printing
                tree.write(filepath, encoding="utf-8", xml_declaration=True)
                
                # Update metadata
                old = self.filament_metadata.get(filename)
                if old:
                    self.search_index.unindex_filament(filename, old)
                metadata = self._parse_metadata(filepath, filename)
                if metadata:
                    self.filament_metadata[filename] = metadata
                    self.search_index.index_filament(filename, metadata)
                self._bump_version()
                
                self.logger.info(f"Successfully saved filament profile to {filepath}")
                return filename

            except Exception as e:
                ErrorLogger.log_error(e, {"context": "Error saving filament profile"})
                # Optionally re-raise or handle it so the UI can be notified
                raise

    def batch_update(self, filenames: List[str], updates: Dict[str, Any]) -> Tuple[int, List[str]]:
        """
        Apply the same field updates to multiple filament files.
        
        Args:
            filenames: List of filament filenames to update.
            updates: Dictionary of field names to new values.
            
        Returns:
            Tuple of (number of successfully updated files, list of failed filenames).
        """
        updated = 0
        errors = []
        for filename in filenames:
            filepath = os.path.join(FDM_DIR, filename)
            if not os.path.exists(filepath):
                errors.append(filename)
                continue
            try:
                tree = ET.parse(filepath)
                root = tree.getroot()
                self._apply_updates_to_xml(root, updates)
                ET.indent(tree, space="  ", level=0)
                tree.write(filepath, encoding="utf-8", xml_declaration=True)
                
                # Invalidate caches and refresh metadata
                self.filament_cache.pop(filename, None)
                self._cache_mtimes.pop(filename, None)
                old = self.filament_metadata.get(filename)
                if old:
                    self.search_index.unindex_filament(filename, old)
                metadata = self._parse_metadata(filepath, filename)
                if metadata:
                    self.filament_metadata[filename] = metadata
                    self.search_index.index_filament(filename, metadata)
                updated += 1
            except Exception as e:
                ErrorLogger.log_error(e, {"context": f"Error batch updating {filename}"})
                errors.append(filename)
        
        if updated:
            self._bump_version()
        self.logger.info(f"Batch update: {updated} updated, {len(errors)} failed.")
        return updated, errors
    
    def _apply_updates_to_xml(self, root: ET.Element, updates: Dict[str, Any]) -> None:
        """
        Apply field updates to a filament XML tree in place.
        
        Creates missing sections when needed. Updates are matched by local tag
        name so both namespaced and plain documents are supported.
        
        Args:
            root: Root element of the filament document.
            updates: Field names mapped to their new values.
        """
        name_fields = {'brand', 'material', 'color', 'label'}
        metadata_fields = {'color_code', 'description', 'image', 'vendor'}
        properties_fields = {'diameter', 'density', 'weight'}
        usage_fields = {'initial_quantity', 'used_quantity', 'cost_per_kg', 'last_used'}
        
        def ensure_section(path: List[str]) -> ET.Element:
            node = root
            for tag in path:
                child = _find_child(node, tag)
                if child is None:
                    child = ET.SubElement(node, tag)
                node = child
            return node
        
        for key, value in updates.items():
            if value is None:
                continue
            if key in name_fields:
                parent = ensure_section(['metadata', 'name'])
            elif key in metadata_fields:
                parent = ensure_section(['metadata'])
            elif key in properties_fields:
                parent = ensure_section(['properties'])
            elif key in usage_fields:
                parent = ensure_section(['usage'])
            else:
                parent = ensure_section(['custom'])
                for field in parent:
                    if _local_name(field.tag) == 'field' and field.get('name') == key:
                        field.text = str(value)
                        break
                else:
                    field = ET.SubElement(parent, 'field', name=str(key))
                    field.text = str(value)
                continue
            
            elem = _find_child(parent, key)
            if elem is None:
                elem = ET.SubElement(parent, key)
            elem.text = str(value)

    def get_low_stock(self, threshold_pct: float = 20.0) -> Dict[str, Dict[str, Any]]:
        """
        Return filaments whose remaining quantity is below the threshold.
        
        Args:
            threshold_pct: Percentage of the initial quantity below which a
                filament is considered low stock (0-100).
            
        Returns:
            Dictionary of {filename: metadata} for low-stock filaments.
        """
        low_stock = {}
        for filename, meta in self.filament_metadata.items():
            initial = _to_float(meta.get('initial_quantity'), 0.0)
            remaining = _to_float(meta.get('remaining_quantity'), 0.0)
            if initial > 0 and (remaining / initial * 100.0) < threshold_pct:
                low_stock[filename] = meta
        return low_stock

    def get_file_bytes(self, filename: str) -> Optional[bytes]:
        """Read the raw bytes of a filament file (used for undo snapshots)."""
        filepath = os.path.join(FDM_DIR, filename)
        try:
            with open(filepath, 'rb') as f:
                return f.read()
        except OSError:
            return None

    def restore_file(self, filename: str, content: bytes) -> bool:
        """
        Restore a filament file from raw bytes and refresh its metadata.
        
        Args:
            filename: Name of the file to restore inside FDM_DIR.
            content: Raw bytes to write.
            
        Returns:
            True on success, False otherwise.
        """
        with self._lock:
            filepath = os.path.join(FDM_DIR, filename)
            try:
                with open(filepath, 'wb') as f:
                    f.write(content)
                self.filament_cache.pop(filename, None)
                self._cache_mtimes.pop(filename, None)
                old = self.filament_metadata.get(filename)
                if old:
                    self.search_index.unindex_filament(filename, old)
                metadata = self._parse_metadata(filepath, filename)
                if metadata:
                    self.filament_metadata[filename] = metadata
                    self.search_index.index_filament(filename, metadata)
                self._bump_version()
                return True
            except Exception as e:
                ErrorLogger.log_error(e, {"context": f"Error restoring filament {filename}"})
                return False

    def delete_filament(self, filename: str) -> bool:
        """Deletes a filament profile from the filesystem."""
        with self._lock:
            filepath = os.path.join(FDM_DIR, filename)
            if os.path.exists(filepath):
                try:
                    os.remove(filepath)
                    # Remove from metadata, index and cache
                    old = self.filament_metadata.pop(filename, None)
                    if old:
                        self.search_index.unindex_filament(filename, old)
                    self.filament_cache.pop(filename, None)
                    self._cache_mtimes.pop(filename, None)
                    self._bump_version()
                    self.logger.info(f"Deleted filament file: {filepath}")
                    return True
                except Exception as e:
                    ErrorLogger.log_error(e, {"context": f"Error deleting filament {filename}", "filepath": filepath})
                    return False
            else:
                self.logger.warning(f"Attempted to delete non-existent file: {filepath}")
                return False

    def export_to_zip(self, target_path: str):
        """Zips the contents of the FDM_DIR."""
        self.logger.info(f"Exporting filament profiles to {target_path}")
        if not os.path.exists(FDM_DIR) or not os.listdir(FDM_DIR):
            self.logger.warning("FDM directory is empty or does not exist. Nothing to export.")
            raise ValueError("No filament profiles to export.")
        
        with zipfile.ZipFile(target_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, _, files in os.walk(FDM_DIR):
                for file in files:
                    if file.lower().endswith('.xml') or file.lower().endswith('.fdm_material'):
                        filepath = os.path.join(root, file)
                        zipf.write(filepath, os.path.basename(filepath))
        self.logger.info("Export completed successfully.")

    def import_from_zip(self, source_path: str):
        """Extracts a zip file into the FDM_DIR, overwriting existing files."""
        self.logger.info(f"Importing filament profiles from {source_path}")
        if not os.path.exists(FDM_DIR):
            os.makedirs(FDM_DIR)
        
        with zipfile.ZipFile(source_path, 'r') as zipf:
            zipf.extractall(FDM_DIR)
        self._load_metadata()
        self._bump_version()
        self.logger.info("Import completed successfully. Files extracted to FDM directory.")
