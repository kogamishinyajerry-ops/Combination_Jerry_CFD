import pyvista as pv
import sys

def render_slice(vtk_path, output_png, field='T', cmap='coolwarm', clim=None):
    # Enable offscreen rendering
    pv.start_xvfb() # safe to call even if not on linux, mostly
    pv.global_theme.off_screen = True
    
    mesh = pv.read(vtk_path)
    
    # slice at z = 1.75 mid-height
    slice_xy = mesh.slice(normal='z', origin=(0, 0, 1.75))
    # slice at y = 3.05 mid-depth
    slice_xz = mesh.slice(normal='y', origin=(0, 3.05, 0))
    
    plotter = pv.Plotter(shape=(1, 2), off_screen=True, window_size=[1600, 600])
    
    plotter.subplot(0, 0)
    plotter.add_text(f"XY Mid-Plane (Z=1.75m) - {field}", font_size=12)
    sargs = dict(title_font_size=16, label_font_size=14, shadow=True, fmt="%.2f")
    plotter.add_mesh(slice_xy, scalars=field, cmap=cmap, clim=clim, scalar_bar_args=sargs)
    plotter.view_xy()
    
    plotter.subplot(0, 1)
    plotter.add_text(f"XZ Mid-Plane (Y=3.05m) - {field}", font_size=12)
    plotter.add_mesh(slice_xz, scalars=field, cmap=cmap, clim=clim, scalar_bar_args=sargs)
    plotter.view_xz()
    
    plotter.screenshot(output_png)
    print(f"Saved {output_png}")

if __name__ == '__main__':
    vtk_file = sys.argv[1]
    out_file = sys.argv[2]
    field = sys.argv[3] if len(sys.argv) > 3 else 'T'
    render_slice(vtk_file, out_file, field)
