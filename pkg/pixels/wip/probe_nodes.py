import bpy
t=bpy.data.node_groups.new("x","CompositorNodeTree")
for k in """ShaderNodeMath ShaderNodeVectorMath ShaderNodeMapRange ShaderNodeClamp ShaderNodeMix ShaderNodeCombineXYZ ShaderNodeSeparateXYZ ShaderNodeVectorRotate ShaderNodeRadialTiling FunctionNodeGetVectorComponent FunctionNodeFloatToInt FunctionNodeIntegerMath FunctionNodeBooleanMath FunctionNodeBitMath FunctionNodeCompare FunctionNodeRandomValue FunctionNodeHashValue GeometryNodeSwitch GeometryNodeIndexSwitch GeometryNodeMenuSwitch NodeImplicitConversion ShaderNodeTexChecker ShaderNodeTexGradient ShaderNodeTexBrick ShaderNodeTexMagic ShaderNodeTexWhiteNoise ShaderNodeTexWave ShaderNodeTexNoise ShaderNodeTexVoronoi ShaderNodeTexGabor CompositorNodeImageCoordinates FunctionNodeInputInt FunctionNodeInputIntVector FunctionNodeInputBool FunctionNodeInputVector""".split():
    try: n=t.nodes.new(k)
    except Exception as e: print("REFUSED",k,e); continue
    print("==",k)
    print("  in", [(s.identifier,s.type,getattr(s,'default_value',None) if not hasattr(getattr(s,'default_value',None),'__len__') else (tuple(s.default_value) if s.type!='STRING' else s.default_value),s.enabled) for s in n.inputs])
    print("  out",[(s.identifier,s.type,s.enabled) for s in n.outputs])
    for p in n.bl_rna.properties:
        if p.identifier in bpy.types.Node.bl_rna.properties: continue
        print("  ",p.identifier,p.type, [e.identifier for e in p.enum_items] if p.type=='ENUM' else getattr(p,'default',None), getattr(n,p.identifier,None))
