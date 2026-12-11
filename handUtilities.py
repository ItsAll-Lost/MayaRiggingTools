import math

import maya.cmds as mc
from maya.api.OpenMaya import MVector

from mayaRiggingTools.core.mayaUtilities import CreateBox, GetPosAsMVec, SetCtrlStyle




def CreateHandPrimitive(palmCenter, palmSize, nameBase, palmColor=(0.5, 0.5, 0.5)):
   
    palmName = f"{nameBase}_handPrimitive"
    palm = CreateBox(palmName, 1.0)
    mc.setAttr(f"{palm}.scale", palmSize[0], palmSize[1], palmSize[2], type="double3")
    mc.makeIdentity(palm, apply=True)
    mc.xform(palm, ws=True, t=(palmCenter.x, palmCenter.y, palmCenter.z))

    SetCtrlStyle(palm, palmColor, 1.0)
    return palm



def FingerJointPositions(basePos, direction, fingerLength, jointCount):
    
    if jointCount < 2:
        raise ValueError("a finger needs at least 2 joints")

    dirVec = direction.normal()
    segmentLength = fingerLength / (jointCount - 1)

    positions = []
    for i in range(jointCount):
        positions.append(basePos + dirVec * segmentLength * i)
    return positions


def CreateFingerJoints(jntPositions, fingerName, jointRadius=0.5):
    
    jnts = []
    ctrls = []
    ctrlGrps = []

    parent = None
    for i, pos in enumerate(jntPositions):
        jntName = f"{fingerName}_jnt_{i + 1}"
        mc.select(clear=True)
        jnt = mc.joint(n=jntName, p=(pos.x, pos.y, pos.z))
        if parent:
            mc.parent(jnt, parent)
        parent = jnt
        jnts.append(jnt)

        mc.setAttr(f"{jnt}.radius", jointRadius)

        ctrlName = f"{jntName}_ctrl"
        ctrl = mc.circle(n=ctrlName, r=jointRadius * 1.5, nr=(0, 0, 1))[0]
        ctrlGrp = mc.group(ctrl, n=f"{ctrlName}_grp")
        mc.matchTransform(ctrlGrp, jnt)
        ctrls.append(ctrl)
        ctrlGrps.append(ctrlGrp)

    return jnts, ctrls, ctrlGrps


def RigFinger(jnts, ctrls, nameBase, controllerColor, controllerThickness):

    for jnt, ctrl in zip(jnts, ctrls):
        mc.parentConstraint(ctrl, jnt, maintainOffset=True)
        SetCtrlStyle(ctrl, controllerColor, controllerThickness)

    fingerGrp = mc.group(em=True, n=f"{nameBase}_finger_grp")
    for ctrl in ctrls:
        grp = mc.listRelatives(ctrl, p=True)[0]
        mc.parent(grp, fingerGrp, relative=True)

    return fingerGrp




def FingerBasePositions(palmCenter, palmSize, fingerCount, spreadDegrees=60.0):
   
    if fingerCount < 1:
        raise ValueError("a hand needs at least one finger")

    positions = []
    halfWidth = palmSize[0] * 0.5
    topY = palmSize[1] * 0.5

    if fingerCount == 1:
        offsets = [0.0]
    else:
        offsets = [
            -halfWidth + (2.0 * halfWidth) * (i / (fingerCount - 1))
            for i in range(fingerCount)
        ]

    spreadRadians = math.radians(spreadDegrees)

    for i, xOffset in enumerate(offsets):
        base = MVector(palmCenter.x + xOffset, palmCenter.y + topY, palmCenter.z)

        if fingerCount == 1:
            angle = 0.0
        else:
            angle = -spreadRadians * 0.5 + spreadRadians * (i / (fingerCount - 1))
        direction = MVector(math.sin(angle), math.cos(angle), 0.0)

        positions.append((base, direction))

    return positions
