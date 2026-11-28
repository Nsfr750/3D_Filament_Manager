"""
Undo/Redo manager for filament edit operations.

This module implements a bounded undo/redo history for the operations that
mutate filament data (add, edit, delete, batch edit). Each recorded action
stores everything needed to revert and re-apply the change: raw file
snapshots for edits and deletions, and the saved payload for additions.
"""
import logging
from typing import Any, Dict, List, Optional


class UndoManager:
    """
    Bounded undo/redo stack for filament data mutations.

    Actions are recorded as dictionaries:

    - ``{'type': 'add', 'filename': str, 'after': bytes}``
      Undo removes the created file; redo restores its bytes.
    - ``{'type': 'edit', 'filename': str, 'before': bytes, 'after': bytes}``
      Undo restores the previous file bytes; redo restores the new bytes.
    - ``{'type': 'delete', 'filename': str, 'before': bytes}``
      Undo restores the deleted file bytes; redo deletes the file again.
    - ``{'type': 'batch', 'files': [(filename, before_bytes)], 'updates': dict}``
      Undo restores every snapshot; redo re-applies the batch update.
    - ``{'type': 'delete_multi', 'files': [(filename, before_bytes)]}``
      Undo restores every snapshot; redo deletes the files again.

    Attributes:
        data_manager: The FilamentManager instance used to apply reversals.
        max_history: Maximum number of actions kept in the undo stack.
    """

    def __init__(self, data_manager, max_history: int = 50):
        """
        Initialize the UndoManager.

        Args:
            data_manager: FilamentManager used to perform undo/redo operations.
            max_history: Maximum number of undoable actions retained.
        """
        self.data_manager = data_manager
        self.max_history = max_history
        self.logger = logging.getLogger(__name__)
        self._undo_stack: List[Dict[str, Any]] = []
        self._redo_stack: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------
    def record(self, action: Dict[str, Any]) -> None:
        """
        Record a completed action so it can be undone.

        Args:
            action: Action dictionary as described in the class docstring.
        """
        self._undo_stack.append(action)
        if len(self._undo_stack) > self.max_history:
            self._undo_stack.pop(0)
        # Any new action invalidates the redo history
        self._redo_stack.clear()

    def can_undo(self) -> bool:
        """Return True if there is an action available to undo."""
        return bool(self._undo_stack)

    def can_redo(self) -> bool:
        """Return True if there is an action available to redo."""
        return bool(self._redo_stack)

    def undo_description(self) -> Optional[str]:
        """Return a short description of the action that would be undone."""
        return self._describe(self._undo_stack[-1]) if self._undo_stack else None

    def redo_description(self) -> Optional[str]:
        """Return a short description of the action that would be redone."""
        return self._describe(self._redo_stack[-1]) if self._redo_stack else None

    @staticmethod
    def _describe(action: Dict[str, Any]) -> str:
        """Build a human readable description for an action."""
        action_type = action.get('type', 'edit')
        filename = action.get('filename', '')
        if action_type in ('batch', 'delete_multi'):
            return f"{action_type.replace('_', ' ')} ({len(action.get('files', []))} files)"
        return f"{action_type} {filename}".strip()

    # ------------------------------------------------------------------
    # Undo / Redo
    # ------------------------------------------------------------------
    def undo(self) -> Optional[str]:
        """
        Revert the most recent action.

        Returns:
            A description of the reverted action, or None if nothing to undo.
        """
        if not self._undo_stack:
            return None
        action = self._undo_stack.pop()
        try:
            self._revert(action)
            self._redo_stack.append(action)
            return self._describe(action)
        except Exception as e:
            self.logger.error(f"Undo failed for {action}: {e}")
            # Push it back so state stays consistent
            self._undo_stack.append(action)
            return None

    def redo(self) -> Optional[str]:
        """
        Re-apply the most recently undone action.

        Returns:
            A description of the re-applied action, or None if nothing to redo.
        """
        if not self._redo_stack:
            return None
        action = self._redo_stack.pop()
        try:
            self._apply(action)
            self._undo_stack.append(action)
            return self._describe(action)
        except Exception as e:
            self.logger.error(f"Redo failed for {action}: {e}")
            self._redo_stack.append(action)
            return None

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _revert(self, action: Dict[str, Any]) -> None:
        """Revert a single recorded action."""
        action_type = action['type']
        if action_type == 'add':
            self.data_manager.delete_filament(action['filename'])
        elif action_type == 'delete':
            self.data_manager.restore_file(action['filename'], action['before'])
        elif action_type == 'edit':
            self.data_manager.restore_file(action['filename'], action['before'])
        elif action_type in ('batch', 'delete_multi'):
            for filename, before in action['files']:
                if before is not None:
                    self.data_manager.restore_file(filename, before)
        else:
            raise ValueError(f"Unknown action type: {action_type}")

    def _apply(self, action: Dict[str, Any]) -> None:
        """Re-apply a single recorded action."""
        action_type = action['type']
        if action_type == 'add':
            self.data_manager.restore_file(action['filename'], action['after'])
        elif action_type == 'delete':
            self.data_manager.delete_filament(action['filename'])
        elif action_type == 'edit':
            self.data_manager.restore_file(action['filename'], action['after'])
        elif action_type == 'batch':
            self.data_manager.batch_update(
                [f for f, _ in action['files']], action['updates'])
        elif action_type == 'delete_multi':
            for filename, _ in action['files']:
                self.data_manager.delete_filament(filename)
        else:
            raise ValueError(f"Unknown action type: {action_type}")
