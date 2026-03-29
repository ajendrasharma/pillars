from __future__ import annotations

import logging

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QGraphicsScene, QGraphicsView,
    QGraphicsPathItem, QGraphicsProxyWidget
)
from PySide6.QtGui import QPainter, QPainterPath, QPen, QColor, QWheelEvent, QMouseEvent
from PySide6.QtCore import Qt, Signal, QPoint, QPointF

from apps.tasks.controllers.task_manager import TaskManager
from apps.tasks.ui.kanban_board import TaskCard

logger = logging.getLogger("pillars.tasks.dependency_view")


class PanningGraphicsView(QGraphicsView):
    """A QGraphicsView subclass that supports panning via middle-click and zooming via Ctrl+Wheel."""
    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        self._is_panning = False
        self._pan_start_pos = QPoint()

    def wheelEvent(self, event: QWheelEvent):
        if event.modifiers() & Qt.ControlModifier:
            zoom_in_factor = 1.25
            zoom_out_factor = 1 / zoom_in_factor
            if event.angleDelta().y() > 0:
                zoom_factor = zoom_in_factor
            else:
                zoom_factor = zoom_out_factor
            self.scale(zoom_factor, zoom_factor)
        else:
            super().wheelEvent(event)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MiddleButton:
            self._is_panning = True
            self._pan_start_pos = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MiddleButton:
            self._is_panning = False
            self.setCursor(Qt.ArrowCursor)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._is_panning:
            delta = event.pos() - self._pan_start_pos
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            self._pan_start_pos = event.pos()
            event.accept()
        else:
            super().mouseMoveEvent(event)


class DependencyView(QWidget):
    """Project DAG Viewer using QGraphicsView and exact TaskCard proxies."""
    
    task_edit_requested = Signal(str, str)
    task_archived = Signal(str)

    def __init__(self, task_manager: TaskManager, parent=None):
        super().__init__(parent)
        self._tm = task_manager
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.scene = QGraphicsScene(self)
        self.scene.setBackgroundBrush(QColor("#1A1B20"))
        
        self.view = PanningGraphicsView(self.scene)
        self.view.setStyleSheet("border: none;")
        layout.addWidget(self.view)
        
    def _on_task_archived(self, task_id: str):
        task = self._tm.get_task(task_id)
        if task:
            task.status = "archived"
            self._tm.update_task(task)
            self.refresh()
            
    def refresh(self, filter_text: str = "", sort_by_date: bool = False):
        self.scene.clear()
        
        # Get tasks by iterating through projects as requested
        tasks = []
        for proj in self._tm.all_projects:
            for t in proj.tasks:
                if t.status != "archived":
                    tasks.append(t)

        if filter_text:
            f = filter_text.lower()
            tasks = [t for t in tasks if f in t.title.lower() or any(f in tag.lower() for tag in t.tags)]
        
        if not tasks:
            logger.debug("DependencyView: no tasks to render — skipping graph build.")
            return
        
        logger.debug("DependencyView: starting graph render for %d task(s).", len(tasks))
        try:
            self._render_graph(tasks)
            logger.debug("DependencyView: graph render complete.")
        except Exception as exc:
            import traceback
            logger.error("DependencyView render failed: %s", exc, exc_info=True)
            traceback.print_exc()
            self.scene.clear()
            from PySide6.QtWidgets import QLabel
            err_lbl = QLabel(
                f"⚠️  Graph render failed:\n{exc}\n\n"
                "Check the console for details.\n"
                "This may be caused by a circular dependency or malformed task data."
            )
            err_lbl.setWordWrap(True)
            err_lbl.setStyleSheet(
                "color: #EF4444; background: #1A0A0A; border: 1px solid #EF4444; "
                "border-radius: 8px; padding: 16px; font-size: 13px;"
            )
            err_lbl.setFixedWidth(480)
            err_lbl.adjustSize()
            proxy = self.scene.addWidget(err_lbl)
            proxy.setPos(0, 0)
            self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40))

    def _render_graph(self, tasks):
        task_by_id = {str(t.task_id): t for t in tasks}
        layers = {}
        path = set()
        
        def get_layer(tid):
            if tid in layers:
                return layers[tid]
                
            t = task_by_id.get(tid)
            if not t or not t.blocked_by:
                layers[tid] = 0
                return 0
                
            if tid in path:
                logger.error(
                    "DependencyView topological sort: CYCLE detected involving task '%s' (%s). Current path: %s",
                    t.title, tid, path,
                )
                raise RecursionError(f"Cycle detected involving task '{t.title}' ({tid})")
                
            path.add(tid)
            max_blocker_layer = -1
            for b in t.blocked_by:
                if b not in task_by_id:
                    # Orphaned reference - skip gracefully
                    logger.warning(
                        "DependencyView: orphaned blocker ID '%s' referenced by task '%s' (%s) — skipping.",
                        b, t.title, tid,
                    )
                    continue
                layer_val = get_layer(b)
                if layer_val > max_blocker_layer:
                    max_blocker_layer = layer_val
            path.remove(tid)
            
            layers[tid] = max_blocker_layer + 1
            return layers[tid]
            
        layer_groups = {}
        for t in tasks:
            tid = str(t.task_id)
            depth = get_layer(tid)
            layer_groups.setdefault(depth, []).append(tid)

        proxies = {}
        # Calculate optimal heights per layer to vertically center the nodes naturally
        for depth, tids in layer_groups.items():
            for index, tid in enumerate(tids):
                t = task_by_id[tid]
                
                # Reuse Kanban's TaskCard
                card = TaskCard(t, is_blocked=self._tm.is_task_blocked(t))
                card.setMinimumWidth(300)
                card.setMaximumWidth(300)
                card.edit_requested.connect(lambda pid=tid: self.task_edit_requested.emit(pid, ""))
                card.archive_requested.connect(self._on_task_archived)
                
                proxy = self.scene.addWidget(card)
                # Ensure geometry calculation layout occurs
                card.adjustSize()
                
                x_pos = depth * 400
                y_pos = index * 200
                proxy.setPos(x_pos, y_pos)
                proxies[tid] = proxy
                
        # Draw edges after all proxies are successfully established and sized
        pen_default = QPen(QColor("#4B5563"), 2)
        pen_success = QPen(QColor("#10B981"), 2)
        
        for t in tasks:
            tid = str(t.task_id)
            if tid not in proxies: 
                continue
                
            dest_proxy = proxies[tid]
            dest_bounds = dest_proxy.boundingRect()
            dest_anchor = dest_proxy.pos() + QPointF(0, dest_bounds.height() / 2)
            
            for blocker_id in t.blocked_by:
                if blocker_id not in proxies: 
                    continue
                    
                src_proxy = proxies[blocker_id]
                src_bounds = src_proxy.boundingRect()
                src_anchor = src_proxy.pos() + QPointF(src_bounds.width(), src_bounds.height() / 2)
                
                bezier = QPainterPath()
                bezier.moveTo(src_anchor)
                
                horizontal_dist = max(50.0, (dest_anchor.x() - src_anchor.x()) / 3.0)
                cp1 = QPointF(src_anchor.x() + horizontal_dist, src_anchor.y())
                cp2 = QPointF(dest_anchor.x() - horizontal_dist, dest_anchor.y())
                
                bezier.cubicTo(cp1, cp2, dest_anchor)
                
                edge_item = QGraphicsPathItem(bezier)
                blocker_task = task_by_id[blocker_id]
                if blocker_task.status == "done":
                    edge_item.setPen(pen_success)
                else:
                    edge_item.setPen(pen_default)
                    
                # Put paths behind to avoid clipping card touches
                edge_item.setZValue(-1)
                self.scene.addItem(edge_item)
                
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-100, -100, 100, 100))

