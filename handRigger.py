import importlib

import maya.cmds as mc
import mayaRiggingTools.core.mayaUtilities
importlib.reload(mayaRiggingTools.core.mayaUtilities)
import mayaRiggingTools.core.handUtilities
importlib.reload(mayaRiggingTools.core.handUtilities)

from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox,
    QDoubleSpinBox, QColorDialog, QSpinBox, QCheckBox, QGroupBox, QTabWidget,
    QWidget,
)
from PySide6.QtGui import QRegularExpressionValidator, QColor

from mayaRiggingTools.core.mayaWidget import QMayaWidget
from mayaRiggingTools.core.mayaUtilities import (
    SetCtrlStyle, CreateBox, GetPosAsMVec,
)
from mayaRiggingTools.core.handUtilities import (
    CreateHandPrimitive, FingerJointPositions,
    CreateFingerJoints, RigFinger, FingerBasePositions,
)


class HandRiggerException(Exception):
    pass



class HandRigger:


    def __init__(self):
        self.nameBase = None
        self.palmJnt = None

        self.fingerCount = 4
        self.jointsPerFinger = 3
        self.fingerLength = 6.0
        self.spreadDegrees = 60.0
        self.jointRadius = 0.4

        self.buildPrimitive = True
        self.palmWidth = 4.0
        self.palmHeight = 4.0
        self.palmDepth = 1.0

        self.controllerColor = (1.0, 1.0, 0.0)
        self.controllerThickness = 2.0

        self._fingerBases = None
        self._fingerJoints = []
        self._fingerCtrls = []
        self._primitive = None


    def CollectPalmJoint(self):
        selection = mc.ls(sl=True)
        if not selection or len(selection) != 1:
            raise HandRiggerException(
                f"{selection} is the wrong selection: select exactly one palm joint"
            )

        palm = selection[0]
        if mc.objectType(palm) != "joint":
            raise HandRiggerException(f"{palm} is not a joint, select the palm joint")

        self.palmJnt = palm
        return palm


    def FingerLayout(self):
        if not self.palmJnt:
            raise HandRiggerException("collect the palm joint first")

        palmPos = GetPosAsMVec(self.palmJnt)
        palmSize = (self.palmWidth, self.palmHeight, self.palmDepth)

        self._fingerBases = FingerBasePositions(
            palmPos, palmSize, self.fingerCount, self.spreadDegrees
        )
        return self._fingerBases


    def BuildJoints(self):
       
        if not self.palmJnt:
            raise HandRiggerException("collect the palm joint first")
        if not self.nameBase:
            raise HandRiggerException("enter a name base")

        self.FingerLayout()

        self._fingerJoints = []
        self._fingerCtrls = []

        for i, (basePos, direction) in enumerate(self._fingerBases):
            fingerName = f"{self.nameBase}_finger_{i + 1}"
            positions = FingerJointPositions(
                basePos, direction, self.fingerLength, self.jointsPerFinger
            )
            jnts, ctrls, ctrlGrps = CreateFingerJoints(
                positions, fingerName, self.jointRadius
            )
            mc.parent(jnts[0], self.palmJnt)
            self._fingerJoints.append(jnts)
            self._fingerCtrls.append(ctrls)

        return self._fingerJoints


    def BuildPrimitive(self):
        if not self.palmJnt:
            raise HandRiggerException("collect the palm joint first")
        if not self.nameBase:
            raise HandRiggerException("enter a name base")

        self.DeletePrimitive()
        palmPos = GetPosAsMVec(self.palmJnt)
        self._primitive = CreateHandPrimitive(
            palmPos,
            (self.palmWidth, self.palmHeight, self.palmDepth),
            self.nameBase,
        )
        return self._primitive

    def DeletePrimitive(self):
        if self._primitive and mc.objExists(self._primitive):
            mc.delete(self._primitive)
        self._primitive = None


    def RigHand(self):
        if not self._fingerJoints:
            raise HandRiggerException("build the finger joints first")
        if not self.nameBase:
            raise HandRiggerException("enter a name base")

        fingerGrps = []
        for i, (jnts, ctrls) in enumerate(zip(self._fingerJoints, self._fingerCtrls)):
            fingerName = f"{self.nameBase}_finger_{i + 1}"
            fingerGrp = RigFinger(
                jnts, ctrls, fingerName,
                self.controllerColor, self.controllerThickness,
            )
            fingerGrps.append(fingerGrp)

        rigGrp = mc.group(em=True, n=f"{self.nameBase}_hand_rig_grp")
        for grp in fingerGrps:
            mc.parent(grp, rigGrp)
        if self._primitive and mc.objExists(self._primitive):
            mc.parent(self._primitive, rigGrp)

        mc.parent(rigGrp, self.palmJnt)
        return rigGrp





class HandRiggerWidget(QMayaWidget):


    def __init__(self):
        super().__init__()
        self.setWindowTitle("Hand Rigger")
        self.setMinimumWidth(420)

        self.rigger = HandRigger()

        masterLayout = QVBoxLayout()
        self.setLayout(masterLayout)

        self.tabs = QTabWidget()
        masterLayout.addWidget(self.tabs)

        self.tabs.addTab(self.BuildSetupTab(), "Setup")
        self.tabs.addTab(self.BuildFingerTab(), "Fingers")
        self.tabs.addTab(self.BuildPrimitiveTab(), "Outline")
        self.tabs.addTab(self.BuildColorTab(), "Color")

        self.rigBtn = QPushButton("Rig Hand")
        self.rigBtn.clicked.connect(self.RigBtnClicked)
        masterLayout.addWidget(self.rigBtn)

        self.RefreshPrimitiveCheckbox()
        self.UpdateColorBtn()


    def BuildSetupTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        layout.addWidget(QLabel(
            "Select the palm joint and give the rig a name."
        ))

        jntLayout = QHBoxLayout()
        layout.addLayout(jntLayout)
        jntLayout.addWidget(QLabel("Palm joint:"))
        self.palmLineEdit = QLineEdit()
        self.palmLineEdit.setReadOnly(True)
        jntLayout.addWidget(self.palmLineEdit)
        collectBtn = QPushButton("<<<")
        collectBtn.clicked.connect(self.CollectPalmBtnClicked)
        jntLayout.addWidget(collectBtn)

        nameLayout = QHBoxLayout()
        layout.addLayout(nameLayout)
        nameLayout.addWidget(QLabel("name base:"))
        self.nameBaseLineEdit = QLineEdit()
        self.nameBaseLineEdit.setValidator(
            QRegularExpressionValidator("[a-zA-Z_]+[0-9]*")
        )
        self.nameBaseLineEdit.textChanged.connect(self.NameBaseChanged)
        nameLayout.addWidget(self.nameBaseLineEdit)

        layout.addStretch()
        return tab


    def BuildFingerTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        fingerBox = QGroupBox("Finger configuration")
        boxLayout = QVBoxLayout(fingerBox)

        countLayout = QHBoxLayout()
        boxLayout.addLayout(countLayout)
        countLayout.addWidget(QLabel("Finger count:"))
        self.fingerCountSpin = QSpinBox()
        self.fingerCountSpin.setRange(1, 5)
        self.fingerCountSpin.setValue(self.rigger.fingerCount)
        self.fingerCountSpin.valueChanged.connect(self.FingerCountChanged)
        countLayout.addWidget(self.fingerCountSpin)

        jointsLayout = QHBoxLayout()
        boxLayout.addLayout(jointsLayout)
        jointsLayout.addWidget(QLabel("Joints per finger:"))
        self.jointsPerFingerSpin = QSpinBox()
        self.jointsPerFingerSpin.setRange(2, 5)
        self.jointsPerFingerSpin.setValue(self.rigger.jointsPerFinger)
        self.jointsPerFingerSpin.valueChanged.connect(self.JointsPerFingerChanged)
        jointsLayout.addWidget(self.jointsPerFingerSpin)

        lengthLayout = QHBoxLayout()
        boxLayout.addLayout(lengthLayout)
        lengthLayout.addWidget(QLabel("Finger length:"))
        self.fingerLengthSpin = QDoubleSpinBox()
        self.fingerLengthSpin.setRange(0.5, 50.0)
        self.fingerLengthSpin.setSingleStep(0.5)
        self.fingerLengthSpin.setValue(self.rigger.fingerLength)
        self.fingerLengthSpin.valueChanged.connect(self.FingerLengthChanged)
        lengthLayout.addWidget(self.fingerLengthSpin)

        spreadLayout = QHBoxLayout()
        boxLayout.addLayout(spreadLayout)
        spreadLayout.addWidget(QLabel("Finger spread:"))
        self.spreadSpin = QDoubleSpinBox()
        self.spreadSpin.setRange(0.0, 180.0)
        self.spreadSpin.setSingleStep(5.0)
        self.spreadSpin.setValue(self.rigger.spreadDegrees)
        self.spreadSpin.valueChanged.connect(self.SpreadChanged)
        spreadLayout.addWidget(self.spreadSpin)

        radiusLayout = QHBoxLayout()
        boxLayout.addLayout(radiusLayout)
        radiusLayout.addWidget(QLabel("Joint radius:"))
        self.jointRadiusSpin = QDoubleSpinBox()
        self.jointRadiusSpin.setRange(0.05, 5.0)
        self.jointRadiusSpin.setSingleStep(0.05)
        self.jointRadiusSpin.setValue(self.rigger.jointRadius)
        self.jointRadiusSpin.valueChanged.connect(self.JointRadiusChanged)
        radiusLayout.addWidget(self.jointRadiusSpin)

        layout.addWidget(fingerBox)

        self.buildJointsBtn = QPushButton("Build Finger Joints")
        self.buildJointsBtn.clicked.connect(self.BuildJointsBtnClicked)
        layout.addWidget(self.buildJointsBtn)

        layout.addStretch()
        return tab


    def BuildPrimitiveTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.primitiveCheckBox = QCheckBox("Create a primitive cube hand model")
        self.primitiveCheckBox.setChecked(self.rigger.buildPrimitive)
        self.primitiveCheckBox.toggled.connect(self.PrimitiveToggled)
        layout.addWidget(self.primitiveCheckBox)

        self.palmSettingsBox = QGroupBox("Palm size")
        palmLayout = QVBoxLayout(self.palmSettingsBox)
        layout.addWidget(self.palmSettingsBox)

        self.palmWidthSpin = self.AddPalmSpin(
            palmLayout, "Width:", self.rigger.palmWidth, self.PalmWidthChanged
        )
        self.palmHeightSpin = self.AddPalmSpin(
            palmLayout, "Height:", self.rigger.palmHeight, self.PalmHeightChanged
        )
        self.palmDepthSpin = self.AddPalmSpin(
            palmLayout, "Depth:", self.rigger.palmDepth, self.PalmDepthChanged
        )

        self.buildPrimitiveBtn = QPushButton("Apply Primitive")
        self.buildPrimitiveBtn.clicked.connect(self.BuildPrimitiveBtnClicked)
        layout.addWidget(self.buildPrimitiveBtn)

        self.deletePrimitiveBtn = QPushButton("Delete Primitive")
        self.deletePrimitiveBtn.clicked.connect(self.DeletePrimitiveBtnClicked)
        layout.addWidget(self.deletePrimitiveBtn)

        layout.addStretch()
        return tab

    def AddPalmSpin(self, layout, label, value, callback):
        row = QHBoxLayout()
        layout.addLayout(row)
        row.addWidget(QLabel(label))
        spin = QDoubleSpinBox()
        spin.setRange(0.1, 100.0)
        spin.setSingleStep(0.5)
        spin.setValue(value)
        spin.valueChanged.connect(callback)
        row.addWidget(spin)
        return spin


    def BuildColorTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        thicknessLayout = QHBoxLayout()
        layout.addLayout(thicknessLayout)
        thicknessLayout.addWidget(QLabel("Controller thickness:"))
        self.thicknessSpinBox = QDoubleSpinBox()
        self.thicknessSpinBox.setRange(1.0, 10.0)
        self.thicknessSpinBox.setSingleStep(0.5)
        self.thicknessSpinBox.setValue(self.rigger.controllerThickness)
        self.thicknessSpinBox.valueChanged.connect(self.ThicknessChanged)
        thicknessLayout.addWidget(self.thicknessSpinBox)

        colorLayout = QHBoxLayout()
        layout.addLayout(colorLayout)
        colorLayout.addWidget(QLabel("Controller color:"))
        self.colorBtn = QPushButton()
        self.colorBtn.setFixedWidth(60)
        self.colorBtn.clicked.connect(self.ColorBtnClicked)
        colorLayout.addWidget(self.colorBtn)

        layout.addStretch()
        return tab


    def NameBaseChanged(self, text):
        self.rigger.nameBase = text

    def FingerCountChanged(self, value):
        self.rigger.fingerCount = value

    def JointsPerFingerChanged(self, value):
        self.rigger.jointsPerFinger = value

    def FingerLengthChanged(self, value):
        self.rigger.fingerLength = value

    def SpreadChanged(self, value):
        self.rigger.spreadDegrees = value

    def JointRadiusChanged(self, value):
        self.rigger.jointRadius = value

    def PrimitiveToggled(self, checked):
        self.rigger.buildPrimitive = checked
        self.RefreshPrimitiveCheckbox()

    def PalmWidthChanged(self, value):
        self.rigger.palmWidth = value

    def PalmHeightChanged(self, value):
        self.rigger.palmHeight = value

    def PalmDepthChanged(self, value):
        self.rigger.palmDepth = value

    def ThicknessChanged(self, value):
        self.rigger.controllerThickness = value

    def RefreshPrimitiveCheckbox(self):
        enabled = self.rigger.buildPrimitive
        self.palmSettingsBox.setEnabled(enabled)
        self.buildPrimitiveBtn.setEnabled(enabled)
        self.deletePrimitiveBtn.setEnabled(enabled)

    def CollectPalmBtnClicked(self):
        try:
            palm = self.rigger.CollectPalmJoint()
            self.palmLineEdit.setText(palm)
        except HandRiggerException as e:
            QMessageBox.critical(self, "Failed to collect palm joint",f"{e}")

    def BuildJointsBtnClicked(self):
        try:
            self.rigger.nameBase = self.nameBaseLineEdit.text()
            jnts = self.rigger.BuildJoints()
            
        except (HandRiggerException, ValueError) as e:
            QMessageBox.critical(self, "Failed to build joints",f"{e}")

    def BuildPrimitiveBtnClicked(self):
        try:
            self.rigger.nameBase = self.nameBaseLineEdit.text()
            self.rigger.BuildPrimitive()
        except (HandRiggerException, ValueError) as e:
            QMessageBox.critical(self, "Failed to build primitive",f"{e}")

    def DeletePrimitiveBtnClicked(self):
        self.rigger.DeletePrimitive()

    def ColorBtnClicked(self):
        r, g, b = self.rigger.controllerColor
        color = QColorDialog.getColor(
            QColor.fromRgbF(r, g, b), self, "Controller Color"
        )
        if color.isValid():
            self.rigger.controllerColor = (
                color.redF(), color.greenF(), color.blueF()
            )
            self.UpdateColorBtn()

    def UpdateColorBtn(self):
        r, g, b = self.rigger.controllerColor
        self.colorBtn.setStyleSheet(
            f"background-color: rgb({int(r * 255)}, {int(g * 255)}, {int(b * 255)});"
        )

    def RigBtnClicked(self):
        try:
            self.rigger.nameBase = self.nameBaseLineEdit.text()
            rigGrp = self.rigger.RigHand()
            
        except (HandRiggerException, ValueError) as e:
            QMessageBox.critical(self, "Failed to rig hand womp womp...",f"{e}")

    def GetWidgetHash(self):
        return "c4f1e2b7a9d3b0e6f8c1a2d4e5f60718293a4b5c6d7e8f9a0b1c2d3e4f5a6b"


HandRiggerWidget().show()
