"""
Blender Script: Remove the rectangular surface/plane from the CGM sensor model.

HOW TO USE:
1. Open Blender
2. File → Import → glTF 2.0 (.glb/.gltf) → Select sensor.glb
3. Open Scripting workspace (top tab bar → Scripting)
4. Click "New" to create a new text block
5. Paste this entire script
6. Click "Run Script" (▶ button)
7. File → Export → glTF 2.0 (.glb/.gltf)
   - Set format to "glTF Binary (.glb)"
   - Save as sensor.glb (overwrite the old one)
8. Copy the new sensor.glb to your project's static/ folder
"""

import bpy
import bmesh

# Deselect everything first
bpy.ops.object.select_all(action='DESELECT')

# Strategy: Find and delete flat plane-like objects
# The rectangular surface is typically a separate mesh that is very flat (thin in Z or one axis)

deleted = []

for obj in bpy.data.objects:
    if obj.type != 'MESH':
        continue
    
    # Get the bounding box dimensions
    dims = obj.dimensions
    
    # A flat rectangular surface will have one dimension very close to 0
    # and the other two dimensions relatively large
    min_dim = min(dims.x, dims.y, dims.z)
    max_dim = max(dims.x, dims.y, dims.z)
    
    # Check if the object is very flat (plane-like)
    # A plane has one near-zero dimension compared to others
    if max_dim > 0 and (min_dim / max_dim) < 0.02:
        # Additional check: count vertices - planes typically have 4 vertices
        mesh = obj.data
        vert_count = len(mesh.vertices)
        face_count = len(mesh.polygons)
        
        # Planes or simple flat surfaces: few vertices, few faces
        if vert_count <= 100 and face_count <= 50:
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            deleted.append(f"{obj.name} (verts={vert_count}, faces={face_count}, dims={dims.x:.3f}x{dims.y:.3f}x{dims.z:.3f})")

# Delete selected objects
if deleted:
    bpy.ops.object.delete()
    print(f"\n✅ Removed {len(deleted)} flat surface(s):")
    for d in deleted:
        print(f"   - {d}")
else:
    print("\n⚠ No obvious flat surfaces found automatically.")
    print("   You may need to manually select the surface in the 3D viewport:")
    print("   1. Switch to Edit Mode (Tab)")
    print("   2. Set selection mode to 'Face' (3)")
    print("   3. Click on the rectangular surface faces")
    print("   4. Press X → Delete Faces")
    print("   5. Switch back to Object Mode (Tab)")
    print("\n   Alternatively, try this: In Object Mode, right-click each object")
    print("   and look at its properties to find the flat plane mesh.")
    
    # List all mesh objects so user can identify the surface manually
    print("\n   All mesh objects in scene:")
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            dims = obj.dimensions
            print(f"   - '{obj.name}': {len(obj.data.vertices)} verts, {len(obj.data.polygons)} faces, dims={dims.x:.3f}x{dims.y:.3f}x{dims.z:.3f}")

print("\nDone! Now export: File → Export → glTF 2.0 (.glb)")
