import sys
from paraview.simple import *

if len(sys.argv) < 3:
    print("Usage: pvpython render.py <input.vtk> <output.png> [field]")
    sys.exit(1)

input_vtk = sys.argv[1]
output_png = sys.argv[2]
field = 'T'
if len(sys.argv) > 3:
    field = sys.argv[3]

reader = LegacyVTKReader(FileNames=[input_vtk])
SetActiveSource(reader)

# XY Plane Slice (top-down view)
slice1 = Slice(Input=reader)
slice1.SliceType = 'Plane'
slice1.SliceType.Origin = [1.88, 3.05, 1.75]
# Use XZ plane for visualization at Y=3.05m
slice1.SliceType.Normal = [0.0, 1.0, 0.0]

renderView1 = GetActiveViewOrCreate('RenderView')
renderView1.ViewSize = [1200, 800]
# Looking from side (Y-axis)
renderView1.CameraPosition = [1.88, 20.0, 1.75]
renderView1.CameraFocalPoint = [1.88, 3.05, 1.75]
renderView1.CameraViewUp = [0.0, 0.0, 1.0]
renderView1.CameraParallelProjection = 1
renderView1.CameraParallelScale = 2.5
renderView1.Background = [1, 1, 1]

sliceDisplay = Show(slice1, renderView1)
if field == 'U':
    ColorBy(sliceDisplay, ('CELLS', field, 'Magnitude'))
else:
    ColorBy(sliceDisplay, ('CELLS', field))
LUT = GetColorTransferFunction(field)
LUT.ApplyPreset('Cool to Warm', True)

if field == 'T':
    LUT.RescaleTransferFunction(295.15, 303.15)
elif field == 'U':
    LUT.RescaleTransferFunction(0.0, 3.0) # cap velocity at 3m/s for visibility

# scalar bar
scalarBar = GetScalarBar(LUT, renderView1)
scalarBar.Title = field + (' (K)' if field=='T' else ' (m/s)')
scalarBar.ComponentTitle = ''
scalarBar.TitleColor = [0, 0, 0]
scalarBar.LabelColor = [0, 0, 0]
sliceDisplay.SetScalarBarVisibility(renderView1, True)

Render()
SaveScreenshot(output_png, renderView1)
print("Saved " + output_png)
