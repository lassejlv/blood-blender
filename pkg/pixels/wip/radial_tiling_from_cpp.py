import re,os
s=open(os.path.expanduser('~/blender-src/source/blender/blenlib/intern/radial_tiling_shared.hh')).read()
s=s[s.index('#ifdef ADAPT_TO_GEOMETRY_NODES\nstatic ccl_device float4'):]
s=re.sub(r'/\*.*?\*/','',s,flags=re.S)
# preprocessor
out=[];stack=[]
for l in s.split('\n'):
    if l.startswith('#'):
        d=l.split()
        if d[0]=='#ifdef': stack.append(d[1]=='ADAPT_TO_GEOMETRY_NODES')
        elif d[0]=='#ifndef': stack.append(d[1]!='ADAPT_TO_GEOMETRY_NODES')
        elif d[0].startswith('#if'): stack.append(True)
        elif d[0]=='#else': stack[-1]=not stack[-1]
        elif d[0]=='#endif': stack.pop()
        elif l.startswith('#  '): pass
        continue
    if all(stack): out.append(l)
s='\n'.join(out)
s=re.sub(r'CHECK_ONLY_IN_GEOMETRY_NODES_IMPLEMENTATION\((\w+)\)',r'\1',s)
s=re.sub(r'float\((\d+\.\d+)\)',r'\1',s)
s=s.replace('STATIC_ONLY_IN_GEOMETRY_NODES_IMPLEMENTATION','').replace('ccl_device','').replace('static','')
open('/tmp/rt1.txt','w').write(s)
print(len(s.split('\n')))
# statements onto one line
lines=[];cur=''
for l in s.split('\n'):
    t=l.strip()
    if not t: continue
    cur=(cur+' '+t).strip() if cur else t
    if re.search(r'[;{}]$',t) : lines.append(cur);cur=''
fn={'atanf':'std.f32.atan','atan2f':'std.f32.atan2','cosf':'std.f32.cos','sinf':'std.f32.sin','tanf':'std.f32.tan','sqrtf':'std.f32.sqrt','fabsf':'std.f32.abs','floorf':'std.f32.floor','fractf':'mf_fract','sqr':'rt_square','mix':'rt_mix'}
def args(t):
    r=[];d=0;c=''
    for ch in t:
        if ch in '([': d+=1
        if ch in ')]': d-=1
        if ch==',' and d==0: r.append(c.strip());c=''
        else: c+=ch
    r.append(c.strip());return r
def conv(l):
    l=l.rstrip(';')
    l=re.sub(r'std::atan2f?\(coord.y, coord.x\)','',l)
    # the angle from the x axis
    l=l.replace('atan2f(coord.y, coord.x) + float(coord.y < 0.0) * M_2PI_F','rt_angle(coord)')
    l=l.replace('M_PI_F / r_gon_sides','rt_pi_over(r_gon_sides)')
    l=re.sub(r'M_PI_F - floorf\(r_gon_sides\) \* segment_divider_A_angle_bisector','rt_pi_minus(floorf(r_gon_sides) * segment_divider_A_angle_bisector)',l)
    l=re.sub(r'x_axis_A_coord (>=|<) M_2PI_F - (\w+) ([-+]) (\w+)',r'x_axis_A_coord.to_f64() \1 rt_tau(\2, \3\4)',l)
    l=re.sub(r'x_axis_A_coord (>=|<) M_2PI_F - (\w+)',r'x_axis_A_coord.to_f64() \1 rt_tau(\2, 0.0)',l)
    l=l.replace(', --',', ').replace('rt_tau(','rt_tau(')
    l=re.sub(r'float\((\w+ > \w+)\) \*',r'(if \1 { 1.0 } else { 0.0 }) *',l)
    l=re.sub(r'\((r_gon_sides != 2\.0)\) \? (.*) : 0\.0$',r'if \1 { \2 } else { 0.0 }',l)
    l=l.replace('-1.0','-1.0')
    for k,v in fn.items(): l=re.sub(r'(?<![\w.])'+k+r'\(',v+'(',l)
    l=re.sub(r'^float (\w+) = ',r'let \1 = ',l)
    l=re.sub(r'^float2 (\w+) = ',r'let \1 = ',l)
    m=re.match(r'^(return|out_variables =) make_float4\((.*)\)$',l)
    if m: l='return ['+', '.join(args(m.group(2)))+']'
    m=re.match(r'^if \((.*)\) \{$',l)
    if m: l='if '+m.group(1)+' {'
    return l
res=[];ind=0
for l in lines:
    l=conv(l)
    if l.startswith('}'): ind-=1
    if l=='else {' and res and res[-1].strip()=='}': res[-1]=res[-1]+' else {';ind+=1;continue
    if l.startswith('else if (') and res[-1].strip()=='}': res[-1]=res[-1]+' else if '+l[9:-3]+' {' ;ind+=1;continue
    res.append('    '*ind+l)
    if l.endswith('{'): ind+=1
o='\n'.join(res)
for a,b in (('_MSA_','_mirrored_to_'),('_SA_','_signed_to_'),('_A_','_to_'),('_R_','_per_')): o=o.replace(a,b)
open(os.path.expanduser('~/.capy/work/rt.blood'),'w').write(o)
ren=[('segment_divider_to_next_segment_divider','segment_angle'),('nearest_segment_divider_mirrored_to_coord','mirrored'),('nearest_segment_divider_signed_to_coord','signed'),
('inner_last_bevel_start_to_last_angle_bisector','inner_to_half'),('inner_last_bevel_start_to_x_axis','inner_start'),
('l_angle_bisector_per_l_last_angle_bisector','ratio'),('l_coord_per_l_last_angle_bisector','l_ratio'),('l_coord_per_l_bevel_start','l_ratio'),
('normalize_based_on_l_l_angle_bisector','by_bisector'),('normalize_based_on_l_angle_bisector','by_bisector'),('normalize_based_on_l_coord','by_coord'),
('spline_start_outer_last_bevel_start','outer_spline'),('spline_start_to_bevel_start','spline'),('outer_last_bevel_start_to_angle_bisector','outer_to_half'),
('x_axis_to_outer_last_bevel_start','outer_start'),('segment_divider_to_angle_bisector','half_angle'),('segment_divider_to_coord','in_segment'),
('last_angle_bisector_to_x_axis','last_half'),('last_segment_divider_to_x_axis','last_angle'),('x_axis_to_coord','angle'),
('effective_roundness','effective'),('bevel_start_to_angle_bisector','bevel_to_half'),('segment_divider_to_bevel_start','bevel'),('coord_to_bevel_start','to_bevel'),
('x_axis_to_angle_bisector','rotation'),('l_last_circle_radius','last_radius'),('l_last_angle_bisector','l_last'),('l_angle_bisector','l_bisector'),('l_circle_center','l_center'),
('calculate_r_gon_parameter_field','with_parameter'),('calculate_max_unit_parameter','with_width'),('normalize_r_gon_parameter','normalize'),
('max_unit_parameter','width'),('r_gon_parameter','parameter'),('r_gon_sides','sides'),('r_gon_roundness','roundness')]
for a,b in ren: o=re.sub(r'(?<!\w)'+a+r'(?!\w)',b,o)
o=re.sub(r'let last_circle_center = make_float2\( ?(.*), (last_radius \* std\.f32\.sin\(last_half\) .*)\)$',r'let center_x = \1\n    let center_y = \2',o,flags=re.M)
o=o.replace('let outer_last_bevel_start = last_circle_center + last_radius * make_float2(std.f32.cos(half_angle), std.f32.sin(half_angle))','let start_x = center_x + last_radius * std.f32.cos(half_angle)\n    let start_y = center_y + last_radius * std.f32.sin(half_angle)')
o=o.replace('outer_last_bevel_start.','start_').replace('last_circle_center.','center_')
o=re.sub(r'let (\w+) = 0\.0$',r'let \1: f32 = 0.0',o,flags=re.M)
# let x: f32 = 0.0 followed soon by x = ... at the same depth, unconditionally
L=o.split('\n');out=[];
i=0
for i,l in enumerate(L):
    m=re.match(r'^( *)let l_bisector: f32 = 0\.0$',l)
    if m: continue
    out.append(l)
o='\n'.join(out)
o=re.sub(r'^( *)l_bisector = ',r'\1let l_bisector = ',o,flags=re.M)
o=o.replace('coord.x','x').replace('coord.y','y').replace('rt_angle(coord)','rt_angle(x, y)')
o=o.replace('float4 calculate_out_variables_full_roundness_irregular_circular(bool with_parameter, bool normalize, float sides, float2 coord, float l_coord) {','priv fn rt_round(with_parameter: bool, normalize: bool, sides: f32, x: f32, y: f32, l_coord: f32) -> [f32; 4] {')
o=o.replace('float4 calculate_out_variables_irregular_circular(bool with_parameter, bool with_width, bool normalize, float sides, float roundness, float2 coord, float l_coord) {','priv fn rt_partly_round(\n    with_parameter: bool, with_width: bool, normalize: bool, sides: f32, roundness: f32, x: f32, y: f32, l_coord: f32,\n) -> [f32; 4] {')
o=o.replace('float4 calculate_out_variables(bool with_parameter, bool with_width, bool normalize, float sides, float roundness, float2 coord) {','priv fn rt_tile(with_parameter: bool, with_width: bool, normalize: bool, sides: f32, roundness: f32, x: f32, y: f32) -> [f32; 4] {')
o=o.replace('out_variables = calculate_out_variables_full_roundness_irregular_circular( with_parameter, normalize, sides, coord, l_coord)','return rt_round(with_parameter, normalize, sides, x, y, l_coord)')
o=o.replace('out_variables = calculate_out_variables_irregular_circular(with_parameter, with_width, normalize, sides, roundness, coord, l_coord)','return rt_partly_round(with_parameter, with_width, normalize, sides, roundness, x, y, l_coord)')
o=o[:o.index('    if (x == 0.0) && (y == 0.0) {')]+'}\n'
o=o.replace('    float4 out_variables\n','')
o=re.sub(r'^( *)\}\n(?=priv)',r'\1}\n\n',o,flags=re.M)
def wrap(l,w=118):
    if len(l)<=w: return [l]
    ind=len(l)-len(l.lstrip())
    d=0;best=None
    # last break before an operator at the shallowest depth
    c=[]
    for k,ch in enumerate(l):
        if ch in '([': d+=1
        if ch in ')]': d-=1
        if k<w and re.match(r' (\+|-|\*|/|&&|\|\|) ',l[k:k+4]) and k>ind+20:
            pr={'+':1,'-':1,'*':2,'/':2,'&':0,'|':0}[l[k+1]]
            c.append((d*3+pr,-k))
        if k<w and ch==' ' and l[k-1]==',' : c.append((d*3+0,-k))
    if not c: return [l]
    k=-min(c)[1]
    return [l[:k]]+wrap(' '*(ind+(4 if not getattr(wrap,'on',False) else 0))+l[k+1:],w)
res=[]
for l in o.split('\n'):
    p=wrap(l)
    ind=len(l)-len(l.lstrip())
    res+= [p[0]]+[' '*(ind+4)+q.lstrip() for q in p[1:]]
open(os.path.expanduser('~/.capy/work/rt.blood'),'w').write('\n'.join(res))
