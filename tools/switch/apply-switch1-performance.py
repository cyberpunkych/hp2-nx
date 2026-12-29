#!/usr/bin/env python3
# Performance changes for the original Switch, applied after apply-switch1-overlay.sh.
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
engine = root / "src/engine/SurrealEngine"
files = {}

def load(name):
    if name not in files:
        files[name] = (engine / name).read_text()
    return files[name]

def edit(name, old, new):
    text = load(name)
    if new in text:
        return
    if text.count(old) != 1:
        raise SystemExit(f"{name}: expected one match, found {text.count(old)}:\n{old}")
    files[name] = text.replace(old, new, 1)

def guard(body):
    return "#if defined(FLIPENDO_SWITCH1)\n" + body + "#endif\n"

T = "\t"

# Inline matrix multiplication so constant translations and scales simplify.
mat = load("Math/mat.cpp")
a = mat.index("mat4 mat4::operator*(const mat4 &mult) const")
b = mat.index("/////////////////////////////////////////////////////////////////////////////", a)
ops = mat[a:b]
edit("Math/mat.cpp", ops, "#if !defined(FLIPENDO_SWITCH1)\n" + ops + "#endif\n\n")
inline_ops = """
#if defined(FLIPENDO_SWITCH1)
inline mat4 mat4::operator*(const mat4 &mult) const
{
	mat4 result;
	for (int y = 0; y < 4; y++)
	{
		for (int x = 0; x < 4; x++)
		{
			result.matrix[x + y * 4] =
				matrix[0 * 4 + x] * mult.matrix[y * 4 + 0] +
				matrix[1 * 4 + x] * mult.matrix[y * 4 + 1] +
				matrix[2 * 4 + x] * mult.matrix[y * 4 + 2] +
				matrix[3 * 4 + x] * mult.matrix[y * 4 + 3];
		}
	}
	return result;
}

inline vec4 mat4::operator*(const vec4 &v) const
{
	vec4 result;
	result.x = matrix[0] * v.x + matrix[4] * v.y + matrix[8]  * v.z + matrix[12] * v.w;
	result.y = matrix[1] * v.x + matrix[5] * v.y + matrix[9]  * v.z + matrix[13] * v.w;
	result.z = matrix[2] * v.x + matrix[6] * v.y + matrix[10] * v.z + matrix[14] * v.w;
	result.w = matrix[3] * v.x + matrix[7] * v.y + matrix[11] * v.z + matrix[15] * v.w;
	return result;
}
#endif
"""
text = load("Math/mat.h")
if "inline mat4 mat4::operator*" not in text:
    files["Math/mat.h"] = text + inline_ops

# The visibility buffer only decides which surfaces to draw. The rendered image stays 1280x720.
edit("Render/BspClipper.h",
"""	const int ViewportWidth = 1280;
	const int ViewportHeight = 720;
""",
"""#if defined(FLIPENDO_SWITCH1)
	const int ViewportWidth = 640;
	const int ViewportHeight = 360;
#else
	const int ViewportWidth = 1280;
	const int ViewportHeight = 720;
#endif
""")

# Unclipped triangles keep their original vertices.
edit("Render/BspClipper.cpp",
"""	// Convert barycentric weights to actual vertices
	for (int i = 0; i < numclipvert; i++)
	{
""",
"""	// Convert barycentric weights to actual vertices
#if defined(FLIPENDO_SWITCH1)
	bool direct = numclipvert == 3 && weights == weightsbuffer &&
		weights[0] == 1.0f && weights[1] == 0.0f && weights[2] == 0.0f &&
		weights[3] == 0.0f && weights[4] == 1.0f && weights[5] == 0.0f &&
		weights[6] == 0.0f && weights[7] == 0.0f && weights[8] == 1.0f;
	if (direct)
	{
		for (int i = 0; i < 3; i++)
			clippedvert[i] = vert[i]->position;
	}
	else
#endif
	for (int i = 0; i < numclipvert; i++)
	{
""")

# Reuse the light tree while light positions and radii are unchanged.
edit("Light/LightActorTree.h", "private:\n\tvoid CollectLights",
"""private:
#if defined(FLIPENDO_SWITCH1)
	struct CachedLight
	{
		UActor* actor;
		vec3 location;
		float radius;
	};
	std::vector<CachedLight> CachedLights;
	bool CacheValid = false;
#endif
	void CollectLights""")
edit("Light/LightActorTree.cpp",
"""void LightActorTree::CreateTLAS()
{
""",
"""void LightActorTree::CreateTLAS()
{
#if defined(FLIPENDO_SWITCH1)
	bool same = CacheValid && CachedLights.size() == Lights.size();
	if (same)
	{
		for (size_t i = 0; i < Lights.size(); i++)
		{
			UActor* light = Lights[i];
			const CachedLight& c = CachedLights[i];
			const vec3& l = light->Location();
			if (c.actor != light || c.location.x != l.x || c.location.y != l.y || c.location.z != l.z ||
				c.radius != light->WorldLightRadius())
			{
				same = false;
				break;
			}
		}
	}
	if (same)
		return;
	CachedLights.resize(Lights.size());
	for (size_t i = 0; i < Lights.size(); i++)
		CachedLights[i] = { Lights[i], Lights[i]->Location(), Lights[i]->WorldLightRadius() };
	CacheValid = true;
#endif
""")

# Cache bounds of non-skeletal meshes and movers. Skeletal meshes replace the generic box anyway.
edit("Packages/Engine/Actors/UActor.h",
"""	int LastDrawFrame = -1;
""",
"""	int LastDrawFrame = -1;
#if defined(FLIPENDO_SWITCH1)
	float Switch1PendingTick = 0.0f;
	struct
	{
		bool Valid = false;
		int Type = 0;
		const void* Resource = nullptr;
		float Key[21] = {};
		BBox Box;
	} Switch1Bounds;
#endif
""")

edit("Packages/Engine/Actors/UActor_Render.cpp",
"""	BBox bbox;
	EDrawType dt = (EDrawType)DrawType();
	if (dt == DT_Mesh && Mesh())
	{
		UMesh* mesh = Mesh();
		Coords rotation = Coords::Rotation(Rotation());
""",
"""	BBox bbox;
	EDrawType dt = (EDrawType)DrawType();
#if defined(FLIPENDO_SWITCH1)
	bool switch1Cacheable = false;
	bool switch1Cached = false;
	float switch1Key[21];
	const void* switch1Resource = nullptr;
	USkeletalMesh* switch1Skeletal = nullptr;
	const BBox* switch1Source = nullptr;
	vec3 switch1Scale(1.0f);
	if (dt == DT_Mesh && Mesh())
	{
		UMesh* mesh = Mesh();
		if (engine->LaunchInfo.IsKnowWonder())
			switch1Skeletal = UObject::TryCast<USkeletalMesh>(mesh);
		if (!switch1Skeletal)
		{
			switch1Resource = mesh;
			switch1Source = &mesh->BoundingBox;
			switch1Scale = vec3(DrawScale());
		}
	}
	else if (dt == DT_Brush && Brush())
	{
		if (UMover* mover = UObject::TryCast<UMover>(this))
		{
			switch1Resource = Brush();
			switch1Source = &Brush()->BoundingBox;
			switch1Scale = mover->MainScale().Scale;
		}
	}
	if (switch1Source)
	{
		switch1Cacheable = true;
		const vec3 loc = Location(), pivot = PrePivot();
		const Rotator rot = Rotation();
		const float values[21] = {
			loc.x, loc.y, loc.z, pivot.x, pivot.y, pivot.z,
			switch1Scale.x, switch1Scale.y, switch1Scale.z,
			switch1Source->min.x, switch1Source->min.y, switch1Source->min.z,
			switch1Source->max.x, switch1Source->max.y, switch1Source->max.z,
			0, 0, 0, 0, 0, 0
		};
		std::memcpy(switch1Key, values, sizeof(switch1Key));
		std::memcpy(&switch1Key[15], &rot.Pitch, sizeof(int));
		std::memcpy(&switch1Key[16], &rot.Yaw, sizeof(int));
		std::memcpy(&switch1Key[17], &rot.Roll, sizeof(int));
		if (Switch1Bounds.Valid && Switch1Bounds.Type == (int)dt && Switch1Bounds.Resource == switch1Resource &&
			std::memcmp(Switch1Bounds.Key, switch1Key, sizeof(switch1Key)) == 0)
		{
			switch1Cached = true;
			bbox = Switch1Bounds.Box;
		}
	}
	if (switch1Cached)
	{
	}
	else if (switch1Skeletal)
	{
		bbox = KW::GetRenderBoundingBox(this, switch1Skeletal);
	}
	else
#endif
	if (dt == DT_Mesh && Mesh())
	{
		UMesh* mesh = Mesh();
""")

edit("Packages/Engine/Actors/UActor_Render.cpp",
"""	// Is actor still in the bsp tree at the correct location?
""",
"""#if defined(FLIPENDO_SWITCH1)
	if (switch1Cacheable && !switch1Cached)
	{
		Switch1Bounds.Valid = true;
		Switch1Bounds.Type = (int)dt;
		Switch1Bounds.Resource = switch1Resource;
		std::memcpy(Switch1Bounds.Key, switch1Key, sizeof(switch1Key));
		Switch1Bounds.Box = bbox;
	}
	else if (!switch1Cacheable)
	{
		Switch1Bounds.Valid = false;
	}
#endif

	// Is actor still in the bsp tree at the correct location?
""")
edit("Packages/Engine/Actors/UActor_Render.cpp", '#include "Precomp.h"\n', '#include "Precomp.h"\n#include <cstring>\n')

# Let the GPU finish the previous frame while the CPU simulates the next one.
# Any later access to the Vulkan device waits for that frame first.
cbh = "RenderDevice/Vulkan/CommandBufferManager.h"
cbc = "RenderDevice/Vulkan/CommandBufferManager.cpp"
edit(cbh, "\tvoid WaitForTransfer();\n",
"""#if defined(FLIPENDO_SWITCH1)
	void FinishPendingFrame()
	{
		if (PendingFrame)
			WaitPendingFrame();
	}
	void WaitPendingFrame();
	bool PendingFrame = false;
	bool DeferFrame = false;
#endif
	void WaitForTransfer();
""")

if "void CommandBufferManager::WaitPendingFrame()" not in load(cbc):
    cb = load(cbc)
    a = cb.index("\tif (SwitchStartupPresentTrace())\n\t\tSwitchStartupBegin(\"fence\");")
    b = cb.index("VulkanCommandBuffer* CommandBufferManager::GetTransferCommands()")
    tail = cb[a:b]
    assert tail.rstrip().endswith("}")
    # tail includes the closing brace of SubmitCommands.
    newtail = """#if defined(FLIPENDO_SWITCH1)
    	if (DeferFrame && present)
    	{
    		PendingFrame = true;
    		return;
    	}
    #endif
    """ + tail
    edit(cbc, tail, newtail)

    finish = tail.rstrip()
    finish = finish[:-1]  # remove closing brace
    edit(cbc, "VulkanCommandBuffer* CommandBufferManager::GetTransferCommands()",
    """#if defined(FLIPENDO_SWITCH1)
    void CommandBufferManager::WaitPendingFrame()
    {
    	PendingFrame = false;
    """ + finish + """}
    #endif

    VulkanCommandBuffer* CommandBufferManager::GetTransferCommands()""")


for sig in [
    "void CommandBufferManager::WaitForTransfer()\n{\n",
    "void CommandBufferManager::SubmitCommands(bool present, int presentWidth, int presentHeight, bool presentFullscreen)\n{\n",
    "VulkanCommandBuffer* CommandBufferManager::GetTransferCommands()\n{\n",
    "VulkanCommandBuffer* CommandBufferManager::GetDrawCommands()\n{\n",
]:
    edit(cbc, sig, sig + guard("\tFinishPendingFrame();\n"))

edit(cbc, "CommandBufferManager::~CommandBufferManager()\n{\n",
     "CommandBufferManager::~CommandBufferManager()\n{\n" + guard("\tFinishPendingFrame();\n"))

edit(cbc, "SwapChain->Create(presentWidth, presentHeight, renderer->UseVSync ? 2 : 3, renderer->UseVSync, renderer->Hdr);",
"""#if defined(FLIPENDO_SWITCH1)
			SwapChain->Create(presentWidth, presentHeight, 3, renderer->UseVSync, renderer->Hdr);
#else
			SwapChain->Create(presentWidth, presentHeight, renderer->UseVSync ? 2 : 3, renderer->UseVSync, renderer->Hdr);
#endif""")

vk = "RenderDevice/Vulkan/VulkanRenderDevice.cpp"
for sig in [
    "void VulkanRenderDevice::Flush(bool AllowPrecache)\n{\n",
    "void VulkanRenderDevice::Lock(vec4 InFlashScale, vec4 InFlashFog, vec4 ScreenClear, uint8_t* InHitData, int* InHitSize)\n{\n",
    "void VulkanRenderDevice::ReadPixels(TextureColor* Pixels)\n{\n",
    "void VulkanRenderDevice::UpdateTextureRect(TextureInfo& Info, int U, int V, int UL, int VL)\n{\n",
    "void VulkanRenderDevice::PrecacheTexture(TextureInfo& Info, uint32_t PolyFlags)\n{\n",
    "void VulkanRenderDevice::ClearTextureCache()\n{\n",
]:
    edit(vk, sig, sig + guard("\tCommands->FinishPendingFrame();\n"))

edit(vk, "\tSubmitAndWait(Blit ? true : false, windowWidth, windowHeight, Viewport->IsFullscreen());\n",
"""#if defined(FLIPENDO_SWITCH1)
	Commands->DeferFrame = Blit && !HitData && Samplers->LODBias == LODBias &&
		!SwitchStartupPresentTrace() && !SwitchStartupSaveDrawTrace();
#endif
	SubmitAndWait(Blit ? true : false, windowWidth, windowHeight, Viewport->IsFullscreen());
#if defined(FLIPENDO_SWITCH1)
	Commands->DeferFrame = false;
#endif
""")

# Most objects never disable individual events.
edit("Packages/Core/UObject.cpp",
"""	NameString stateName = GetStateName();
	auto it = DisabledEvents.find(stateName);
	return it == DisabledEvents.end() || it->second.find(ToNameString(name)) == it->second.end();
""",
"""#if defined(FLIPENDO_SWITCH1)
	if (DisabledEvents.empty())
		return true;
#endif
	NameString stateName = GetStateName();
	auto it = DisabledEvents.find(stateName);
	return it == DisabledEvents.end() || it->second.find(ToNameString(name)) == it->second.end();
""")

# Reduce update frequency for pickups, decorations and distant NPCs.
# Skipped time is accumulated and passed to the next update.
edit("Packages/Engine/Actors/UActor.h", "\tfloat Switch1PendingTick = 0.0f;\n",
"""\tfloat Switch1PendingTick = 0.0f;
\tint Switch1VisibleFrame = -1000;
\tuint8_t Switch1TickKind = 0;
""")

edit("Render/VisibleActor.cpp",
"""	// A reflection doesn't show what is behind the mirror.""",
"""	// A reflection doesn't show what is behind the mirror.""")

edit("Render/VisibleActor.cpp",
"""	EDrawType dt = (EDrawType)actor->DrawType();
	if (dt == DT_Mesh && actor->Mesh())
""",
"""#if defined(FLIPENDO_SWITCH1)
	actor->Switch1VisibleFrame = engine->render->FrameCounter;
#endif
	EDrawType dt = (EDrawType)actor->DrawType();
	if (dt == DT_Mesh && actor->Mesh())
""")

tick_helper = r"""#if defined(FLIPENDO_SWITCH1)
#include "Render/RenderSubsystem.h"
#include "Packages/Engine/UViewport.h"
#include "Packages/Core/UClass.h"
#include <surrealwidgets/switch_startup_log.h>
#include "switch1_frame_timing.h"
#include <unordered_map>
#include <chrono>
#include <algorithm>
#include <cctype>
#include <cstdio>

namespace
{
	// 1: every frame, 2: pickup or decoration, 3: NPC
	uint8_t Switch1Classify(UActor* actor)
	{
		if (actor->Switch1TickKind)
			return actor->Switch1TickKind;
		uint8_t kind = 1;
		for (UStruct* cls = actor->Class; cls; cls = cls->BaseStruct)
		{
			std::string name = cls->Name.ToString();
			std::transform(name.begin(), name.end(), name.begin(), [](unsigned char c) { return (char)std::tolower(c); });
			if (name == "loopmover" || name == "splinemanager" || name == "mover")
			{
				kind = 5;
				break;
			}
			if (name.find("cutscene") != std::string::npos || name.find("cutscript") != std::string::npos ||
				name.find("camera") != std::string::npos || name == "basecam" || name == "playerpawn" ||
				name == "harry" || name == "mover" || name == "triggers" || name == "trigger" ||
				name == "projectile" || name == "weapon" || name == "info")
			{
				kind = 1;
				break;
			}
			if (name == "jellybean" || name == "decoration" || name == "particlefx" ||
				name == "actorshadow" || name == "candlef" || name == "emitter" ||
				name == "snailtrail" || name == "pickup" ||
				name.find("jellybean") != std::string::npos ||
				(name.size() > 4 && name.compare(name.size() - 4, 4, "bean") == 0))
			{
				kind = 2;
				break;
			}
			if (name == "pawn")
			{
				kind = 3;
				break;
			}
			if (name == "light")
			{
				kind = 4;
				break;
			}
		}
		actor->Switch1TickKind = kind;
		return kind;
	}

	struct Switch1ActorCost
	{
		double ms = 0;
		int calls = 0;
	};
	std::unordered_map<std::string, Switch1ActorCost> switch1Costs;
	std::unordered_map<UClass*, Switch1ActorCost> switch1FrameCosts;
	int switch1ProfileFrames = 0;
	bool switch1ProfileThisFrame = false;
	bool switch1FrameTiming = false;
	int switch1FrameTicks = 0;
	std::chrono::steady_clock::time_point switch1ProfileStart = std::chrono::steady_clock::now();

	void Switch1PublishTickDetail()
	{
		if (!switch1FrameTiming)
		{
			Switch1TimingSetTickDetail("");
			return;
		}
		UClass* topClass[4] = {};
		double topMs[4] = {};
		int topCalls[4] = {};
		double sum = 0.0;
		for (const auto& item : switch1FrameCosts)
		{
			sum += item.second.ms;
			for (int slot = 0; slot < 4; slot++)
			{
				if (item.second.ms > topMs[slot])
				{
					for (int move = 3; move > slot; move--)
					{
						topClass[move] = topClass[move - 1];
						topMs[move] = topMs[move - 1];
						topCalls[move] = topCalls[move - 1];
					}
					topClass[slot] = item.first;
					topMs[slot] = item.second.ms;
					topCalls[slot] = item.second.calls;
					break;
				}
			}
		}
		char detail[140];
		int used = std::snprintf(detail, sizeof(detail), "n=%d sum=%.1f", switch1FrameTicks, sum);
		for (int slot = 0; slot < 4 && topClass[slot] && used > 0 && used < (int)sizeof(detail) - 1; slot++)
		{
			std::string name = topClass[slot]->Name.ToString();
			used += std::snprintf(detail + used, sizeof(detail) - used, " %s=%.1f/%d",
				name.c_str(), topMs[slot], topCalls[slot]);
		}
		Switch1TimingSetTickDetail(detail);
	}

	void Switch1ProfileFrame(ULevel* level)
	{
		switch1FrameCosts.clear();
		switch1FrameTicks = 0;
		switch1FrameTiming = SwitchStartupLoggingEnabled() && level == engine->Level;
		if (!switch1FrameTiming)
		{
			switch1ProfileThisFrame = false;
			return;
		}
		static unsigned counter = 0;
		switch1ProfileThisFrame = (++counter % 8) == 0;
		if (switch1ProfileThisFrame)
			switch1ProfileFrames++;
		auto now = std::chrono::steady_clock::now();
		if (std::chrono::duration<double>(now - switch1ProfileStart).count() >= 5.0 && switch1ProfileFrames > 0)
		{
			std::vector<std::pair<std::string, Switch1ActorCost>> sorted(switch1Costs.begin(), switch1Costs.end());
			std::sort(sorted.begin(), sorted.end(), [](const auto& a, const auto& b) { return a.second.ms > b.second.ms; });
			std::string line;
			char buf[160];
			for (size_t i = 0; i < sorted.size() && i < 14; i++)
			{
				std::snprintf(buf, sizeof(buf), " %s=%.2f/%.1f", sorted[i].first.c_str(),
					sorted[i].second.ms / switch1ProfileFrames, (double)sorted[i].second.calls / switch1ProfileFrames);
				line += buf;
			}
			for (size_t part = 0; part < sorted.size() && part < 14; part += 4)
			{
				std::string shortLine;
				for (size_t i = part; i < sorted.size() && i < part + 4 && i < 14; i++)
				{
					std::snprintf(buf, sizeof(buf), " %s=%.2f/%.1f", sorted[i].first.c_str(),
						sorted[i].second.ms / switch1ProfileFrames, (double)sorted[i].second.calls / switch1ProfileFrames);
					shortLine += buf;
				}
				SwitchStartupLog("actorcost%s", shortLine.c_str());
			}
			(void)line;
			switch1Costs.clear();
			switch1ProfileFrames = 0;
			switch1ProfileStart = now;
		}
	}

	// Returns false when this actor's update is postponed.
	bool Switch1ScheduleTick(ULevel* level, UActor* actor, float& elapsed)
	{
		if (Switch1Classify(actor) == 1 && actor->Switch1PendingTick == 0.0f)
			return true;
		if (level != engine->Level || !engine->viewport || !engine->viewport->Actor() || !engine->render)
		{
			elapsed += actor->Switch1PendingTick;
			actor->Switch1PendingTick = 0.0f;
			return true;
		}
		UActor* player = engine->viewport->Actor();
		uint8_t kind = Switch1Classify(actor);
		float interval = 0.0f;
		if (kind == 5 && actor != player && actor != engine->CameraActor && !actor->bAlwaysTick() &&
			actor->BasedActors.empty() && actor->ChildActors.empty() && player->ActorBase() != actor)
		{
			vec3 d = actor->Location() - player->Location();
			vec3 c = actor->Location() - engine->CameraLocation;
			float dist2 = std::min(dot(d, d), dot(c, c));
			bool visible = engine->render->FrameCounter - actor->Switch1VisibleFrame <= 8;
			if (!visible && dist2 > 2000.0f * 2000.0f)
				interval = 1.0f / 15.0f;
			else if (!visible && dist2 > 1200.0f * 1200.0f)
				interval = 1.0f / 20.0f;
		}
		else if (kind != 1 && actor != player && actor != engine->CameraActor && !actor->bAlwaysTick() &&
			actor->Owner() != player && actor->ActorBase() != player && player->ActorBase() != actor &&
			actor->Physics() != PHYS_Interpolating && actor->Physics() != PHYS_Projectile &&
			actor->Physics() != PHYS_MovingBrush && actor->BasedActors.empty())
		{
			vec3 d = actor->Location() - player->Location();
			vec3 c = actor->Location() - engine->CameraLocation;
			float dist2 = std::min(dot(d, d), dot(c, c));
			bool visible = engine->render->FrameCounter - actor->Switch1VisibleFrame <= 8;
			if (kind == 2)
			{
				if (dist2 < 120.0f * 120.0f)
					interval = 0.0f;
				else if (visible && dist2 < 600.0f * 600.0f)
					interval = 1.0f / 30.0f;
				else if (visible && dist2 < 1200.0f * 1200.0f)
					interval = 1.0f / 20.0f;
				else if (visible || dist2 < 1500.0f * 1500.0f)
					interval = 1.0f / 15.0f;
				else
					interval = 1.0f / 8.0f;
			}
			else if (kind == 3)
			{
				if (!visible && dist2 > 1800.0f * 1800.0f)
					interval = 1.0f / 10.0f;
				else if (!visible && dist2 > 900.0f * 900.0f)
					interval = 1.0f / 15.0f;
				else if (!visible && dist2 > 400.0f * 400.0f)
					interval = 1.0f / 30.0f;
				else if (visible && dist2 > 1200.0f * 1200.0f)
					interval = 1.0f / 30.0f;
			}
			else if (kind == 4)
			{
				if (!visible && dist2 > 1200.0f * 1200.0f)
					interval = 1.0f / 10.0f;
				else if (!visible && dist2 > 300.0f * 300.0f)
					interval = 1.0f / 20.0f;
			}
		}
		if (interval <= 0.0f || elapsed <= 0.0f)
		{
			elapsed += actor->Switch1PendingTick;
			actor->Switch1PendingTick = 0.0f;
			return true;
		}
		float total = actor->Switch1PendingTick + elapsed;
		if (total + 0.002f < interval)
		{
			actor->Switch1PendingTick = total;
			return false;
		}
		actor->Switch1PendingTick = 0.0f;
		elapsed = total;
		return true;
	}
}
#endif

"""
# Insert helper after the last include.
lvl = load("Packages/Engine/Resources/Level/ULevel.cpp")
if "Switch1ScheduleTick" not in lvl:
    edit("Packages/Engine/Resources/Level/ULevel.cpp", '#include "HP2.h"\n', '#include "HP2.h"\n' + tick_helper)

edit("Packages/Engine/Resources/Level/ULevel.cpp",
"""	// Tick the actor for this turn
	actor->Tick(elapsed);
""",
"""	// Tick the actor for this turn
#if defined(FLIPENDO_SWITCH1)
	float switch1Elapsed = elapsed;
	if (Switch1ScheduleTick(this, actor, switch1Elapsed))
	{
		if ((switch1FrameTiming || switch1ProfileThisFrame) && actor->Class)
		{
			auto start = std::chrono::steady_clock::now();
			actor->Tick(switch1Elapsed);
			double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
			if (switch1FrameTiming)
			{
				auto& frameCost = switch1FrameCosts[actor->Class];
				frameCost.ms += ms;
				frameCost.calls++;
				switch1FrameTicks++;
			}
			if (switch1ProfileThisFrame)
			{
				std::string profileName = actor->Class->Name.ToString();
				auto& cost = switch1Costs[profileName];
				cost.ms += ms;
				cost.calls++;
			}
		}
		else
		{
			actor->Tick(switch1Elapsed);
		}
	}
#else
	actor->Tick(elapsed);
#endif
""")

edit("Packages/Engine/Resources/Level/ULevel.cpp",
"""void ULevel::Tick(float elapsed, bool gamePaused)
{
""",
"""void ULevel::Tick(float elapsed, bool gamePaused)
{
#if defined(FLIPENDO_SWITCH1)
	Switch1ProfileFrame(this);
#endif
""")

edit("Render/VisibleActor.cpp", '#include "Precomp.h"\n', '#include "Precomp.h"\n#if defined(FLIPENDO_SWITCH1)\n#include "Render/RenderSubsystem.h"\n#endif\n')

# Compact the actor list in place instead of allocating a new array every frame.
edit("Packages/Engine/Resources/Level/ULevel.cpp",
"""	Array<UActor*> newActorList;
	newActorList.reserve(Actors.size());
	for (UActor* actor : Actors)
	{
		if (actor)
		{
			actor->Index = (int)newActorList.size();
			newActorList.push_back(actor);
		}
	}
	Actors.swap(newActorList);
""",
"""#if defined(FLIPENDO_SWITCH1)
	size_t switch1Count = 0;
	for (UActor* actor : Actors)
	{
		if (actor)
		{
			actor->Index = (int)switch1Count;
			Actors[switch1Count++] = actor;
		}
	}
	if (switch1Count != Actors.size())
		Actors.resize(switch1Count);
	Switch1PublishTickDetail();
#else
	Array<UActor*> newActorList;
	newActorList.reserve(Actors.size());
	for (UActor* actor : Actors)
	{
		if (actor)
		{
			actor->Index = (int)newActorList.size();
			newActorList.push_back(actor);
		}
	}
	Actors.swap(newActorList);
#endif
""")

# Deleted actors neither tick nor tick their dependencies.
edit("Packages/Engine/Resources/Level/ULevel.cpp",
"""void ULevel::TickActor(float elapsed, UActor* actor)
{
	if (!actor)
		return;
""",
"""void ULevel::TickActor(float elapsed, UActor* actor)
{
	if (!actor)
		return;
#if defined(FLIPENDO_SWITCH1)
	if (actor->bDeleteMe())
		return;
#endif
""")


# Cache rotation calculations. The table is per thread because audio may also convert rotations.
edit("Math/coords.h", '#include "Math/rotator.h"', '#include "Math/rotator.h"\n#include <cstdint>')
edit("Math/coords.h",
"""inline Coords Coords::Rotation(const Rotator& rotator)
{
	return RollRotation(rotator.RollRadians()) * PitchRotation(rotator.PitchRadians()) * YawRotation(rotator.YawRadians());
}""",
"""inline Coords Coords::Rotation(const Rotator& rotator)
{
#if defined(FLIPENDO_SWITCH1)
	struct Entry
	{
		uint64_t Key = ~0ULL;
		Coords Value;
	};
	static thread_local Entry cache[256];
	uint64_t p = (uint64_t)(rotator.Pitch & 0xffff);
	uint64_t y = (uint64_t)(rotator.Yaw & 0xffff);
	uint64_t r = (uint64_t)(rotator.Roll & 0xffff);
	uint64_t key = p | (y << 16) | (r << 32);
	uint32_t h = (uint32_t)(y ^ (p * 31) ^ (r * 131) ^ (y >> 8)) & 255;
	Entry& e = cache[h];
	if (e.Key != key)
	{
		e.Value = RollRotation(rotator.RollRadians()) * PitchRotation(rotator.PitchRadians()) * YawRotation(rotator.YawRadians());
		e.Key = key;
	}
	return e.Value;
#else
	return RollRotation(rotator.RollRadians()) * PitchRotation(rotator.PitchRadians()) * YawRotation(rotator.YawRadians());
#endif
}""")

# Skip clipping planes that contain the entire polygon.
edit("Render/BspClipper.cpp",
"""	for (int p = 0; p < numclipdistances; p++)
	{
		// Clip each edge
		int outputverts = 0;""",
"""	for (int p = 0; p < numclipdistances; p++)
	{
#if defined(FLIPENDO_SWITCH1) && defined(NOSSE)
		if (clipdistance[p] >= 0.0f && clipdistance[numclipdistances + p] >= 0.0f &&
			clipdistance[2 * numclipdistances + p] >= 0.0f)
			continue;
#endif
		// Clip each edge
		int outputverts = 0;""")

# Cache script event resolution. Loading or destroying script objects invalidates it.
edit("Packages/Core/UStruct.h", "class UStruct : public UField\n{\npublic:\n",
"""#if defined(FLIPENDO_SWITCH1)
inline unsigned& Switch1EventGeneration()
{
	static unsigned generation = 1;
	return generation;
}
#endif

class UStruct : public UField
{
public:
#if defined(FLIPENDO_SWITCH1)
	~UStruct() override { ++Switch1EventGeneration(); }
#endif
""")
for cls in ("UState", "UClass", "UStruct"):
    start = f"void {cls}::Load(ObjectStream* stream)\n{{\n"
    edit(f"Packages/Core/{cls}.cpp", start, start + """#if defined(FLIPENDO_SWITCH1)
	struct Invalidate { ~Invalidate() { ++Switch1EventGeneration(); } } invalidate;
#endif
""")

sc = load("VM/ScriptCall.cpp")
if "Switch1FindEventFunctionUncached" not in sc:
    a = sc.index("UFunction* FindEventFunction(UObject* Context, const NameString& name)")
    body = sc[a:]
    replacement = """#if defined(FLIPENDO_SWITCH1)
static UFunction* Switch1FindEventFunctionUncached(UObject* Context, const NameString& name)
#else
UFunction* FindEventFunction(UObject* Context, const NameString& name)
#endif
""" + body[body.index("{"):]
    replacement += """
#if defined(FLIPENDO_SWITCH1)
UFunction* FindEventFunction(UObject* Context, const NameString& name)
{
	struct Entry
	{
		UClass* Class = nullptr;
		int State = 0;
		int Name = 0;
		unsigned Generation = 0;
		UFunction* Function = nullptr;
	};
	static Entry cache[2048];
	int state = Context->GetStateName().GetCompareIndex();
	int eventName = name.GetCompareIndex();
	uint32_t h = (uint32_t)((uintptr_t)Context->Class >> 4) * 2654435761u;
	h ^= (uint32_t)state * 2246822519u;
	h ^= (uint32_t)eventName * 3266489917u;
	h ^= h >> 15;
	Entry& e = cache[h & 2047];
	unsigned generation = Switch1EventGeneration();
	if (e.Generation != generation || e.Class != Context->Class || e.State != state || e.Name != eventName)
	{
		e.Function = Switch1FindEventFunctionUncached(Context, name);
		e.Class = Context->Class;
		e.State = state;
		e.Name = eventName;
		e.Generation = Switch1EventGeneration();
	}
	return e.Function;
}
#endif
"""
    edit("VM/ScriptCall.cpp", body, replacement)

# Consecutive triangles usually use the same texture.
edit("RenderDevice/Vulkan/TextureManager.h",
"""	std::unordered_map<uint64_t, std::unique_ptr<CachedTexture>> TextureCache[2];""",
"""	std::unordered_map<uint64_t, std::unique_ptr<CachedTexture>> TextureCache[2];
#if defined(FLIPENDO_SWITCH1)
	CachedTexture* Switch1LastTexture[2] = {};
	uint64_t Switch1LastTextureId[2] = {};
#endif""")
edit("RenderDevice/Vulkan/TextureManager.cpp",
"""	std::unique_ptr<CachedTexture>& tex = TextureCache[(int)masked][info->CacheID];
	if (!tex)""",
"""#if defined(FLIPENDO_SWITCH1)
	if (Switch1LastTexture[(int)masked] && Switch1LastTextureId[(int)masked] == info->CacheID)
	{
		CachedTexture* last = Switch1LastTexture[(int)masked];
		if (info->bRealtimeChanged)
		{
			info->bRealtimeChanged = 0;
			renderer->Uploads->UploadTexture(last, *info, masked);
		}
		return last;
	}
#endif
	std::unique_ptr<CachedTexture>& tex = TextureCache[(int)masked][info->CacheID];
	if (!tex)""")
edit("RenderDevice/Vulkan/TextureManager.cpp",
"""	else if (info->bRealtimeChanged)
	{
		info->bRealtimeChanged = 0;
		renderer->Uploads->UploadTexture(tex.get(), *info, masked);
	}
	return tex.get();
}""",
"""	else if (info->bRealtimeChanged)
	{
		info->bRealtimeChanged = 0;
		renderer->Uploads->UploadTexture(tex.get(), *info, masked);
	}
#if defined(FLIPENDO_SWITCH1)
	Switch1LastTexture[(int)masked] = tex.get();
	Switch1LastTextureId[(int)masked] = info->CacheID;
#endif
	return tex.get();
}""")
edit("RenderDevice/Vulkan/TextureManager.cpp",
"""void TextureManager::ClearCache()
{
""",
"""void TextureManager::ClearCache()
{
#if defined(FLIPENDO_SWITCH1)
	Switch1LastTexture[0] = nullptr;
	Switch1LastTexture[1] = nullptr;
#endif
""")

# Avoid scanning the whole bounding box of large triangles before rasterizing them.
edit("Render/BspClipper.cpp",
"""	bool boxVisible = false;
	for (int y = by0; y < by1; y++)
""",
"""	bool boxVisible = false;
#if defined(FLIPENDO_SWITCH1)
	if (by1 - by0 > 24)
		boxVisible = true;
#endif
	for (int y = by0; y < by1 && !boxVisible; y++)
""")



# Overlap CPU visibility work with the previous frame on the GPU.
V = "RenderDevice/Vulkan/"
edit("RenderDevice/RenderDevice.h",
"""	virtual void Unlock(bool Blit) = 0;
""",
"""	virtual void Unlock(bool Blit) = 0;
#if defined(FLIPENDO_SWITCH1)
	virtual void Switch1DeferNextLock() {}
#endif
""")

edit("Render/RenderSubsystem.cpp",
"""	Device->Brightness = engine->client->Brightness;
	Device->Lock(vec4(flashScale, 1.0f), vec4(flashFog, 1.0f), vec4(0.0f), nullptr, nullptr);
""",
"""	Device->Brightness = engine->client->Brightness;
#if defined(FLIPENDO_SWITCH1)
	Device->Switch1DeferNextLock();
#endif
	Device->Lock(vec4(flashScale, 1.0f), vec4(flashFog, 1.0f), vec4(0.0f), nullptr, nullptr);
""")

edit(V + "CommandBufferManager.h",
"""	void FinishPendingFrame()
	{
		if (PendingFrame)
			WaitPendingFrame();
	}
""",
"""	void FinishPendingFrame()
	{
		if (Switch1DeferredLock)
		{
			Switch1BeginDeferredLock();
			return;
		}
		if (PendingFrame)
			WaitPendingFrame();
	}
	void Switch1BeginDeferredLock();
	bool Switch1DeferredLock = false;
""")

edit(V + "CommandBufferManager.cpp",
"""VulkanCommandBuffer* CommandBufferManager::GetTransferCommands()
""",
"""#if defined(FLIPENDO_SWITCH1)
void CommandBufferManager::Switch1BeginDeferredLock()
{
	renderer->Switch1BeginDeferredLock();
}
#endif

VulkanCommandBuffer* CommandBufferManager::GetTransferCommands()
""")

edit(V + "VulkanRenderDevice.h",
"""	void Unlock(bool Blit) override;
""",
"""	void Unlock(bool Blit) override;
#if defined(FLIPENDO_SWITCH1)
	void Switch1DeferNextLock() override { Switch1AllowDefer = true; }
	void Switch1BeginDeferredLock();
	bool Switch1AllowDefer = false;
	bool Switch1ViewportPending = false;
	vec4 Switch1DeferredClear = vec4(0.0f);
#endif
""")

edit(V + "VulkanRenderDevice.cpp",
"""void VulkanRenderDevice::Lock(vec4 InFlashScale, vec4 InFlashFog, vec4 ScreenClear, uint8_t* InHitData, int* InHitSize)
{
#if defined(FLIPENDO_SWITCH1)
	Commands->FinishPendingFrame();
#endif
""",
"""#if defined(FLIPENDO_SWITCH1)
void VulkanRenderDevice::Switch1BeginDeferredLock()
{
	if (!Commands->Switch1DeferredLock)
		return;
	Commands->Switch1DeferredLock = false;
	Lock(FlashScale, FlashFog, Switch1DeferredClear, nullptr, nullptr);
	if (Switch1ViewportPending)
	{
		Commands->GetDrawCommands()->setViewport(0, 1, &viewportdesc);
		Switch1ViewportPending = false;
	}
}
#endif

void VulkanRenderDevice::Lock(vec4 InFlashScale, vec4 InFlashFog, vec4 ScreenClear, uint8_t* InHitData, int* InHitSize)
{
#if defined(FLIPENDO_SWITCH1)
	bool defer = Switch1AllowDefer;
	Switch1AllowDefer = false;
	if (defer && !IsLocked && Commands->PendingFrame && !InHitData && Textures->Scene &&
		Textures->Scene->Width == Viewport->GetNativePixelWidth() &&
		Textures->Scene->Height == Viewport->GetNativePixelHeight() &&
		Textures->Scene->Multisample == GetSettingsMultisample())
	{
		FlashScale = InFlashScale;
		FlashFog = InFlashFog;
		Switch1DeferredClear = ScreenClear;
		Switch1ViewportPending = false;
		Commands->Switch1DeferredLock = true;
		return;
	}
	Commands->FinishPendingFrame();
#endif
""")

edit(V + "VulkanRenderDevice.cpp",
"""void VulkanRenderDevice::SetSceneNode(SceneNode* Frame)
{
	auto commands = Commands->GetDrawCommands();
	DrawBatch(commands);
""",
"""void VulkanRenderDevice::SetSceneNode(SceneNode* Frame)
{
#if defined(FLIPENDO_SWITCH1)
	VulkanCommandBuffer* commands = nullptr;
	if (Commands->Switch1DeferredLock)
		Switch1ViewportPending = true;
	else
	{
		commands = Commands->GetDrawCommands();
		DrawBatch(commands);
	}
#else
	auto commands = Commands->GetDrawCommands();
	DrawBatch(commands);
#endif
""")

edit(V + "VulkanRenderDevice.cpp",
"""	viewportdesc.maxDepth = 1.0f;
	commands->setViewport(0, 1, &viewportdesc);
""",
"""	viewportdesc.maxDepth = 1.0f;
#if defined(FLIPENDO_SWITCH1)
	if (commands)
		commands->setViewport(0, 1, &viewportdesc);
#else
	commands->setViewport(0, 1, &viewportdesc);
#endif
""")

edit(V + "VulkanRenderDevice.h",
"""	VertexReserveInfo ReserveVertices(size_t vcount, size_t icount)
	{
""",
"""	VertexReserveInfo ReserveVertices(size_t vcount, size_t icount)
	{
#if defined(FLIPENDO_SWITCH1)
		if (Commands->Switch1DeferredLock)
			Switch1BeginDeferredLock();
#endif
""")

edit(V + "VulkanRenderDevice.h",
"""inline void VulkanRenderDevice::SetPipeline(PipelineState* pipeline)
{
""",
"""inline void VulkanRenderDevice::SetPipeline(PipelineState* pipeline)
{
#if defined(FLIPENDO_SWITCH1)
	if (Commands->Switch1DeferredLock)
		Switch1BeginDeferredLock();
#endif
""")

edit(V + "VulkanRenderDevice.h",
"""inline ivec4 VulkanRenderDevice::GetTextureIndexes(uint32_t PolyFlags, CachedTexture* tex, bool clamp)
{
""",
"""inline ivec4 VulkanRenderDevice::GetTextureIndexes(uint32_t PolyFlags, CachedTexture* tex, bool clamp)
{
#if defined(FLIPENDO_SWITCH1)
	if (Commands->Switch1DeferredLock)
		Switch1BeginDeferredLock();
#endif
""")

edit(V + "VulkanRenderDevice.h",
"""inline ivec4 VulkanRenderDevice::GetTextureIndexes(uint32_t PolyFlags, CachedTexture* tex, CachedTexture* lightmap, CachedTexture* macrotex, CachedTexture* detailtex)
{
""",
"""inline ivec4 VulkanRenderDevice::GetTextureIndexes(uint32_t PolyFlags, CachedTexture* tex, CachedTexture* lightmap, CachedTexture* macrotex, CachedTexture* detailtex)
{
#if defined(FLIPENDO_SWITCH1)
	if (Commands->Switch1DeferredLock)
		Switch1BeginDeferredLock();
#endif
""")

edit(V + "TextureManager.cpp",
"""CachedTexture* TextureManager::GetTexture(TextureInfo* info, bool masked)
{
	if (!info)
		return nullptr;
""",
"""CachedTexture* TextureManager::GetTexture(TextureInfo* info, bool masked)
{
	if (!info)
		return nullptr;
#if defined(FLIPENDO_SWITCH1)
	if (renderer->Commands->Switch1DeferredLock)
		renderer->Switch1BeginDeferredLock();
#endif
""")

edit(V + "UploadManager.cpp",
"""void UploadManager::WaitIfUploadBufferIsFull(int bytes)
{
""",
"""void UploadManager::WaitIfUploadBufferIsFull(int bytes)
{
#if defined(FLIPENDO_SWITCH1)
	if (renderer->Commands->Switch1DeferredLock)
		renderer->Switch1BeginDeferredLock();
#endif
""")

edit(V + "VulkanRenderDevice.cpp",
"""VulkanRenderDevice::~VulkanRenderDevice()
{
""",
"""VulkanRenderDevice::~VulkanRenderDevice()
{
#if defined(FLIPENDO_SWITCH1)
	if (Commands)
		Commands->Switch1DeferredLock = false;
#endif
""")

# Present the single-sampled scene directly, saving a full-screen copy every frame.
edit(V + "SceneTextures.h",
"""	int Width = 0;
	int Height = 0;
	int Multisample = 0;
""",
"""	int Width = 0;
	int Height = 0;
	int Multisample = 0;
#if defined(FLIPENDO_SWITCH1)
	bool Switch1DirectPresent = false;
#endif
""")

edit(V + "SceneTextures.cpp",
"""	ColorBufferView = ImageViewBuilder()
""",
"""#if defined(FLIPENDO_SWITCH1)
	Switch1DirectPresent = SceneSamples == VK_SAMPLE_COUNT_1_BIT && !renderer->Bloom;
#endif

	ColorBufferView = ImageViewBuilder()
""")

edit(V + "DescriptorSetManager.cpp",
"""	write.AddCombinedImageSampler(Present.Set.get(), 0, textures->Scene->PPImageView[0].get(), samplers->PPLinearClamp.get(), VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL);
""",
"""#if defined(FLIPENDO_SWITCH1)
	write.AddCombinedImageSampler(Present.Set.get(), 0, textures->Scene->Switch1DirectPresent ? textures->Scene->ColorBufferView.get() : textures->Scene->PPImageView[0].get(), samplers->PPLinearClamp.get(), VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL);
#else
	write.AddCombinedImageSampler(Present.Set.get(), 0, textures->Scene->PPImageView[0].get(), samplers->PPLinearClamp.get(), VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL);
#endif
""")

edit(V + "VulkanRenderDevice.cpp",
"""	auto srcimage = Textures->Scene->PPImage[GammaCorrectScreenshots ? 1 : 0].get();
""",
"""	auto srcimage = Textures->Scene->PPImage[GammaCorrectScreenshots ? 1 : 0].get();
#if defined(FLIPENDO_SWITCH1)
	if (Textures->Scene->Switch1DirectPresent && !GammaCorrectScreenshots)
		srcimage = Textures->Scene->ColorBuffer.get();
#endif
""")

edit(V + "VulkanRenderDevice.cpp",
"""void VulkanRenderDevice::BlitSceneToPostprocess()
{
	auto buffers = Textures->Scene.get();
	auto cmdbuffer = Commands->GetDrawCommands();
""",
"""void VulkanRenderDevice::BlitSceneToPostprocess()
{
	auto buffers = Textures->Scene.get();
	auto cmdbuffer = Commands->GetDrawCommands();

#if defined(FLIPENDO_SWITCH1)
	if (buffers->Switch1DirectPresent)
	{
		PipelineBarrier direct;
		direct.AddImage(
			buffers->ColorBuffer.get(),
			VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,
			VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL,
			VK_ACCESS_COLOR_ATTACHMENT_READ_BIT | VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,
			VK_ACCESS_SHADER_READ_BIT);
		if (HitData)
		{
			direct.AddImage(buffers->HitBuffer.get(), VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
				VK_ACCESS_COLOR_ATTACHMENT_READ_BIT | VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT, VK_ACCESS_TRANSFER_READ_BIT);
		}
		direct.Execute(cmdbuffer, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
			VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT | (HitData ? VK_PIPELINE_STAGE_TRANSFER_BIT : 0));
		if (HitData)
		{
			VkBufferImageCopy copy = {};
			copy.imageSubresource.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT;
			copy.imageSubresource.layerCount = 1;
			copy.imageOffset = { (int32_t)HitX, (int32_t)HitY, (int32_t)0 };
			copy.imageExtent = { (uint32_t)HitWidth, (uint32_t)HitHeight, (uint32_t)1 };
			cmdbuffer->copyImageToBuffer(buffers->HitBuffer->image, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, buffers->StagingHitBuffer->buffer, 1, &copy);
			PipelineBarrier()
				.AddBuffer(buffers->StagingHitBuffer.get(), VK_ACCESS_TRANSFER_WRITE_BIT, VK_ACCESS_HOST_READ_BIT)
				.Execute(cmdbuffer, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT);
		}
		return;
	}
#endif
""")

# The Switch port never requests hit-detection rendering. Avoid writing the second color attachment.
edit(V + "RenderPassManager.cpp",
"""			builder.AddColorBlendAttachment(colorblend.Create());
			builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().Create());
""",
"""			builder.AddColorBlendAttachment(colorblend.Create());
#if defined(FLIPENDO_SWITCH1)
			builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().ColorWriteMask(0).Create());
#else
			builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().Create());
#endif
""")

edit(V + "RenderPassManager.cpp",
"""				.BlendMode(VK_BLEND_OP_ADD, VK_BLEND_FACTOR_CONSTANT_COLOR, VK_BLEND_FACTOR_ONE_MINUS_SRC_COLOR)
				.Create());
			builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().Create());
""",
"""				.BlendMode(VK_BLEND_OP_ADD, VK_BLEND_FACTOR_CONSTANT_COLOR, VK_BLEND_FACTOR_ONE_MINUS_SRC_COLOR)
				.Create());
#if defined(FLIPENDO_SWITCH1)
			builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().ColorWriteMask(0).Create());
#else
			builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().Create());
#endif
""")


# Lines and points use the same unused hit attachment.
name = V + "RenderPassManager.cpp"
old = """		builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().BlendMode(VK_BLEND_OP_ADD, VK_BLEND_FACTOR_ONE, VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA).Create());
		builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().Create());
"""
new = """		builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().BlendMode(VK_BLEND_OP_ADD, VK_BLEND_FACTOR_ONE, VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA).Create());
#if defined(FLIPENDO_SWITCH1)
		builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().ColorWriteMask(0).Create());
#else
		builder.AddColorBlendAttachment(ColorBlendAttachmentBuilder().Create());
#endif
"""
text = load(name)
if new not in text:
    if text.count(old) != 2:
        raise SystemExit(f"{name}: expected two line/point matches")
    files[name] = text.replace(old, new)

edit(V + "RenderPassManager.cpp",
"""		.AddAttachment(
			VK_FORMAT_R32_UINT,
			renderer->Textures->Scene->SceneSamples,
			VK_ATTACHMENT_LOAD_OP_CLEAR,
			VK_ATTACHMENT_STORE_OP_STORE,
""",
"""		.AddAttachment(
			VK_FORMAT_R32_UINT,
			renderer->Textures->Scene->SceneSamples,
#if defined(FLIPENDO_SWITCH1)
			VK_ATTACHMENT_LOAD_OP_DONT_CARE,
			VK_ATTACHMENT_STORE_OP_DONT_CARE,
#else
			VK_ATTACHMENT_LOAD_OP_CLEAR,
			VK_ATTACHMENT_STORE_OP_STORE,
#endif
""")

edit(V + "RenderPassManager.cpp",
"""		.AddAttachment(
			VK_FORMAT_R32_UINT,
			renderer->Textures->Scene->SceneSamples,
			VK_ATTACHMENT_LOAD_OP_LOAD,
			VK_ATTACHMENT_STORE_OP_STORE,
""",
"""		.AddAttachment(
			VK_FORMAT_R32_UINT,
			renderer->Textures->Scene->SceneSamples,
#if defined(FLIPENDO_SWITCH1)
			VK_ATTACHMENT_LOAD_OP_DONT_CARE,
			VK_ATTACHMENT_STORE_OP_DONT_CARE,
#else
			VK_ATTACHMENT_LOAD_OP_LOAD,
			VK_ATTACHMENT_STORE_OP_STORE,
#endif
""")



# Spread pickup updates and reduce stalls when cutscenes start.
edit('Packages/Engine/Resources/Level/ULevel.cpp',
"\t// Returns false when this actor's update is postponed.\n",
"\tstruct Switch1Spread\n\t{\n\t\tint ran = 0;\n\t\tfloat expected = 0.0f;\n\t\tfloat previous = 0.0f;\n\t};\n\tSwitch1Spread switch1PickupSpread;\n\n\t// Returns false when this actor's update is postponed.\n")
edit('Packages/Engine/Resources/Level/ULevel.cpp',
'\t\tfloat total = actor->Switch1PendingTick + elapsed;\n\t\tif (total + 0.002f < interval)\n\t\t{\n\t\t\tactor->Switch1PendingTick = total;\n\t\t\treturn false;\n\t\t}\n',
'\t\tfloat total = actor->Switch1PendingTick + elapsed;\n\t\tif (total + 0.002f < interval)\n\t\t{\n\t\t\tif (kind == 2)\n\t\t\t\tswitch1PickupSpread.expected += std::min(1.0f, elapsed / interval);\n\t\t\tactor->Switch1PendingTick = total;\n\t\t\treturn false;\n\t\t}\n\t\t// Pickups and decorations often start together. Spread their reduced-rate updates\n\t\t// across frames instead of running all of them in one frame.\n\t\tif (kind == 2)\n\t\t{\n\t\t\tswitch1PickupSpread.expected += std::min(1.0f, elapsed / interval);\n\t\t\tint limit = std::max(6, (int)(switch1PickupSpread.previous * 1.35f) + 3);\n\t\t\tif (switch1PickupSpread.ran >= limit && total < interval * 2.0f)\n\t\t\t{\n\t\t\t\tactor->Switch1PendingTick = total;\n\t\t\t\treturn false;\n\t\t\t}\n\t\t\tswitch1PickupSpread.ran++;\n\t\t}\n')
edit('Packages/Engine/Resources/Level/ULevel.cpp',
'void ULevel::Tick(float elapsed, bool gamePaused)\n{\n#if defined(FLIPENDO_SWITCH1)\n\tSwitch1ProfileFrame(this);\n',
'void ULevel::Tick(float elapsed, bool gamePaused)\n{\n#if defined(FLIPENDO_SWITCH1)\n\tif (this == engine->Level)\n\t{\n\t\tswitch1PickupSpread.previous = switch1PickupSpread.expected;\n\t\tswitch1PickupSpread.expected = 0.0f;\n\t\tswitch1PickupSpread.ran = 0;\n\t}\n\tSwitch1ProfileFrame(this);\n')
edit('VM/Frame.cpp',
'\t\t\t\tint line = func->GetStatementLine(func->Code->Statements[frame->StatementIndex - 1]);\n\t\t\t\tif (line > 0)\n',
'#if defined(FLIPENDO_SWITCH1)\n\t\t\t\t// Compiling script text only to print a warning stalls the game.\n\t\t\t\tname += " statement " + std::to_string(frame->StatementIndex - 1);\n\t\t\t\tname += ": ";\n\t\t\t\tname += GetDisassembly(func->Code->Statements[frame->StatementIndex - 1]);\n#else\n\t\t\t\tint line = func->GetStatementLine(func->Code->Statements[frame->StatementIndex - 1]);\n\t\t\t\tif (line > 0)\n')
edit('VM/Frame.cpp',
'\t\t\t\tname += ": ";\n\t\t\t\tname += GetDisassembly(func->Code->Statements[frame->StatementIndex - 1]);\n\t\t\t}\n\t\t\telse\n\t\t\t{\n\t\t\t\tname += " line " + std::to_string(func->Line);\n',
'\t\t\t\tname += ": ";\n\t\t\t\tname += GetDisassembly(func->Code->Statements[frame->StatementIndex - 1]);\n#endif\n\t\t\t}\n\t\t\telse\n\t\t\t{\n\t\t\t\tname += " line " + std::to_string(func->Line);\n')
edit('VM/Frame.cpp',
'\tif (AllFlags(func->FuncFlags, FunctionFlags::Native))\n\t{\n\t\treturn CallNative(func, instance, args);\n\t}\n',
'\tif (AllFlags(func->FuncFlags, FunctionFlags::Native))\n\t{\n#if defined(FLIPENDO_SWITCH1)\n\t\t// Pure operators are called tens of thousands of times when a cutscene starts.\n\t\t// Evaluate them directly when both arguments already have the expected type.\n\t\tif (args.size() == 2 && func->NativeFuncIndex != 0)\n\t\t{\n\t\t\tconst ExpressionValue& a = args[0];\n\t\t\tconst ExpressionValue& b = args[1];\n\t\t\tconst auto ta = a.GetType(), tb = b.GetType();\n\t\t\tswitch (func->NativeFuncIndex)\n\t\t\t{\n\t\t\tcase 124: case 168:\n\t\t\t{\n\t\t\t\tstatic const NameString n("ComplementEqual_StrStr");\n\t\t\t\tif (ta == ExpressionValueType::ValueString && tb == ExpressionValueType::ValueString && func->Name == n)\n\t\t\t\t\treturn ExpressionValue::BoolValue(StrTools::equals_ignore_case(a.ToString(), b.ToString()));\n\t\t\t\tbreak;\n\t\t\t}\n\t\t\tcase 122: case 201:\n\t\t\t{\n\t\t\t\tstatic const NameString n("EqualEqual_StrStr");\n\t\t\t\tif (ta == ExpressionValueType::ValueString && tb == ExpressionValueType::ValueString && func->Name == n)\n\t\t\t\t\treturn ExpressionValue::BoolValue(a.ToString() == b.ToString());\n\t\t\t\tbreak;\n\t\t\t}\n\t\t\tcase 254: case 255:\n\t\t\t{\n\t\t\t\tstatic const NameString eq("EqualEqual_NameName"), ne("NotEqual_NameName");\n\t\t\t\tif (ta == ExpressionValueType::ValueName && tb == ExpressionValueType::ValueName)\n\t\t\t\t{\n\t\t\t\t\tif (func->Name == eq) return ExpressionValue::BoolValue(a.ToName() == b.ToName());\n\t\t\t\t\tif (func->Name == ne) return ExpressionValue::BoolValue(a.ToName() != b.ToName());\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\t}\n\t\t\tcase 114: case 119:\n\t\t\t{\n\t\t\t\tstatic const NameString eq("EqualEqual_ObjectObject"), ne("NotEqual_ObjectObject");\n\t\t\t\tif (ta == ExpressionValueType::ValueObject && tb == ExpressionValueType::ValueObject)\n\t\t\t\t{\n\t\t\t\t\tif (func->Name == eq) return ExpressionValue::BoolValue(a.ToObject() == b.ToObject());\n\t\t\t\t\tif (func->Name == ne) return ExpressionValue::BoolValue(a.ToObject() != b.ToObject());\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\t}\n\t\t\tcase 146: case 147: case 150: case 151: case 154: case 155:\n\t\t\t\tif (ta == ExpressionValueType::ValueInt && tb == ExpressionValueType::ValueInt)\n\t\t\t\t{\n\t\t\t\t\tstatic const NameString add("Add_IntInt"), sub("Subtract_IntInt"), lt("Less_IntInt"),\n\t\t\t\t\t\tgt("Greater_IntInt"), eq("EqualEqual_IntInt"), ne("NotEqual_IntInt");\n\t\t\t\t\tint x = a.ToInt(), y = b.ToInt();\n\t\t\t\t\tif (func->Name == add) return ExpressionValue::IntValue(x + y);\n\t\t\t\t\tif (func->Name == sub) return ExpressionValue::IntValue(x - y);\n\t\t\t\t\tif (func->Name == lt) return ExpressionValue::BoolValue(x < y);\n\t\t\t\t\tif (func->Name == gt) return ExpressionValue::BoolValue(x > y);\n\t\t\t\t\tif (func->Name == eq) return ExpressionValue::BoolValue(x == y);\n\t\t\t\t\tif (func->Name == ne) return ExpressionValue::BoolValue(x != y);\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\tcase 176: case 177:\n\t\t\t\tif (ta == ExpressionValueType::ValueFloat && tb == ExpressionValueType::ValueFloat)\n\t\t\t\t{\n\t\t\t\t\tstatic const NameString lt("Less_FloatFloat"), gt("Greater_FloatFloat");\n\t\t\t\t\tif (func->Name == lt) return ExpressionValue::BoolValue(a.ToFloat() < b.ToFloat());\n\t\t\t\t\tif (func->Name == gt) return ExpressionValue::BoolValue(a.ToFloat() > b.ToFloat());\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\t}\n\t\t}\n#endif\n\t\treturn CallNative(func, instance, args);\n\t}\n')
edit('VM/Frame.cpp',
"\telse\n\t{\n\t\t// While a singular function runs on an object, every singular call on that object is skipped: the body doesn't\n",
'\telse\n\t{\n#if defined(FLIPENDO_SWITCH1)\n\t\t// HP2 cutscenes split every command character by character in UnrealScript.\n\t\tstatic const NameString parseName("ParseDelimitedString");\n\t\tif (func->Name == parseName && func->StructParent && args.size() >= 3 && args.size() <= 4 &&\n\t\t\tengine->LaunchInfo.IsHarryPotter2())\n\t\t{\n\t\t\tstatic const NameString actorName("Actor");\n\t\t\tif (func->StructParent->Name == actorName)\n\t\t\t{\n\t\t\t\tbool valid = args[0].GetType() == ExpressionValueType::ValueString &&\n\t\t\t\t\targs[1].GetType() == ExpressionValueType::ValueString &&\n\t\t\t\t\targs[2].GetType() == ExpressionValueType::ValueInt &&\n\t\t\t\t\t(args.size() == 3 || args[3].GetType() == ExpressionValueType::ValueBool ||\n\t\t\t\t\t args[3].GetType() == ExpressionValueType::Nothing);\n\t\t\t\tint parms = 0;\n\t\t\t\tfor (UProperty* prop : func->Properties)\n\t\t\t\t{\n\t\t\t\t\tif (AllFlags(prop->PropFlags, PropertyFlags::Parm))\n\t\t\t\t\t{\n\t\t\t\t\t\tparms++;\n\t\t\t\t\t\tif (!AllFlags(prop->PropFlags, PropertyFlags::ReturnParm) &&\n\t\t\t\t\t\t\tAllFlags(prop->PropFlags, PropertyFlags::OutParm))\n\t\t\t\t\t\t\tvalid = false;\n\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t\tif (valid && parms == 5)\n\t\t\t\t{\n\t\t\t\t\tconst std::string& text = args[0].ToString();\n\t\t\t\t\tconst std::string& delimiter = args[1].ToString();\n\t\t\t\t\tint count = args[2].ToInt();\n\t\t\t\t\tbool toEnd = args.size() == 4 && args[3].ToBool();\n\t\t\t\t\tstd::string result;\n\t\t\t\t\tint found = 1;\n\t\t\t\t\tfor (size_t i = 0; i < text.size(); i++)\n\t\t\t\t\t{\n\t\t\t\t\t\tif (delimiter.find(text[i]) != std::string::npos)\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\tif (found == count)\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tif (toEnd)\n\t\t\t\t\t\t\t\t\tresult.append(text, i, std::string::npos);\n\t\t\t\t\t\t\t\treturn ExpressionValue::StringValue(std::move(result));\n\t\t\t\t\t\t\t}\n\t\t\t\t\t\t\tfound++;\n\t\t\t\t\t\t}\n\t\t\t\t\t\telse if (found >= count)\n\t\t\t\t\t\t\tresult.push_back(text[i]);\n\t\t\t\t\t}\n\t\t\t\t\treturn ExpressionValue::StringValue(std::move(result));\n\t\t\t\t}\n\t\t\t}\n\t\t}\n#endif\n\t\t// While a singular function runs on an object, every singular call on that object is skipped: the body doesn\'t\n')
edit('Engine.cpp',
'void Engine::LoadMap(const UnrealURL& url, const std::map<std::string, std::string>& travelInfo)\n',
'#if defined(FLIPENDO_SWITCH1)\nstatic void Switch1PreloadCutscenes(ULevel* level)\n{\n\tif (!level || !engine->LaunchInfo.IsHarryPotter2())\n\t\treturn;\n\tauto start = std::chrono::steady_clock::now();\n\tint count = 0;\n\tstatic const NameString cutscene("CutScene"), fileName("FileName");\n\tfor (UActor* actor : level->Actors)\n\t{\n\t\tif (!actor || !actor->Class || !actor->IsA(cutscene))\n\t\t\tcontinue;\n\t\tfor (UProperty* prop : actor->Class->Properties)\n\t\t{\n\t\t\tif (prop->Name == fileName && prop->ValueType == ExpressionValueType::ValueString && prop->ArrayDimension == 1)\n\t\t\t{\n\t\t\t\tconst std::string& file = *static_cast<const std::string*>(actor->GetProperty(prop));\n\t\t\t\tif (!file.empty())\n\t\t\t\t{\n\t\t\t\t\tengine->packages->Localize(NameString("Cutscenes\\\\" + file), NameString("Thread_0"), NameString("line_0"));\n\t\t\t\t\tcount++;\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\t}\n\t\t}\n\t}\n\tdouble ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();\n\tSwitchStartupLog("preload cutscenes n=%d ms=%.1f", count, ms);\n}\n#endif\n\nvoid Engine::LoadMap(const UnrealURL& url, const std::map<std::string, std::string>& travelInfo)\n')
edit('Engine.cpp',
'\t// SaveGame writes the level package and first calls LoadAll. Doing that here keeps the\n\t// remaining export loads on the loading path instead of a 10-15 s stall on the save.\n',
'#if defined(FLIPENDO_SWITCH1)\n\tSwitch1PreloadCutscenes(Level);\n#endif\n\n\t// SaveGame writes the level package and first calls LoadAll. Doing that here keeps the\n\t// remaining export loads on the loading path instead of a 10-15 s stall on the save.\n')
edit('Engine.cpp',
'\t// IMG_2223 is a save load of Lev_Tut1, and PossessSavedPlayer is that path.\n',
'\t// IMG_2223 is a save load of Lev_Tut1, and PossessSavedPlayer is that path.\n#if defined(FLIPENDO_SWITCH1)\n\tSwitch1PreloadCutscenes(Level);\n#endif\n')

# Run simple actor searches natively and avoid pickup bursts after a long frame.
edit('VM/Iterator.h',
'\tvirtual ~Iterator() = default;\n\tvirtual bool Next() = 0;\n',
'\tvirtual ~Iterator() = default;\n\tvirtual bool Next() = 0;\n#if defined(FLIPENDO_SWITCH1)\n\tvirtual class AllActorsIterator* Switch1AsAllActors() { return nullptr; }\n#endif\n')
edit('VM/Iterator.h',
'\tbool Next() override;\n\nprivate:\n\tUObject* BaseClass = nullptr;\n\tUObject** ReturnValue = nullptr;\n\tNameString MatchTag = "";\n',
'\tbool Next() override;\n#if defined(FLIPENDO_SWITCH1)\n\tAllActorsIterator* Switch1AsAllActors() override { return this; }\n\tUObject** Switch1Output() const { return ReturnValue; }\n#endif\n\nprivate:\n\tUObject* BaseClass = nullptr;\n\tUObject** ReturnValue = nullptr;\n\tNameString MatchTag = "";\n')
edit('VM/Frame.cpp',
'ExpressionEvalResult Frame::Run()\n{',
'#if defined(FLIPENDO_SWITCH1)\n#include "Packages/Engine/Resources/Level/ULevel.h"\n\n// Many HP2 scripts scan every actor to find one by CutName or object name.\n// Run these simple searches natively and leave the matching actor to the script.\nstatic bool Switch1FastActorSearch(Iterator* iterator, Expression* statement, UStruct* func,\n\tUObject* self, void* variables, size_t& nextStatement)\n{\n\tAllActorsIterator* actors = iterator->Switch1AsAllActors();\n\tif (!actors || !engine->Level || !self || !Frame::Traces.empty() || !Frame::Breakpoints.empty() ||\n\t\tFrame::RunState != FrameRunState::Running)\n\t\treturn false;\n\n\tconst auto& st = func->Code->Statements;\n\tsize_t s = iterator->StartStatementIndex;\n\tif (s == 0 || s + 2 >= st.size())\n\t\treturn false;\n\tif (st[s]->Type != ExpressionType::JumpIfNot || st[s + 1]->Type != ExpressionType::Jump ||\n\t\tst[s + 2]->Type != ExpressionType::IteratorNext)\n\t\treturn false;\n\tauto* test = static_cast<JumpIfNotExpression*>(st[s]);\n\tif (func->Code->FindStatementIndex(test->Offset) != (int)(s + 2) ||\n\t\tfunc->Code->FindStatementIndex(static_cast<JumpExpression*>(st[s + 1])->Offset) != (int)iterator->EndStatementIndex)\n\t\treturn false;\n\tif (!test->Condition || test->Condition->Type != ExpressionType::NativeFunction)\n\t\treturn false;\n\tauto* cmp = static_cast<NativeFunctionExpression*>(test->Condition);\n\tif (cmp->Args.size() != 2)\n\t\treturn false;\n\tint idx = cmp->nativeindex;\n\tif (idx != 122 && idx != 124 && idx != 254)\n\t\treturn false;\n\tif (idx >= (int)NativeFunctions::FuncByIndex.size())\n\t\treturn false;\n\tUFunction* op = NativeFunctions::FuncByIndex[idx];\n\tstatic const NameString exact("EqualEqual_StrStr"), ignore("ComplementEqual_StrStr"), names("EqualEqual_NameName");\n\tif (!op || op->Name != (idx == 122 ? exact : idx == 124 ? ignore : names) || !self->IsEventEnabled(op->Name))\n\t\treturn false;\n\n\tExpression* call = static_cast<IteratorExpression*>(statement)->Value;\n\tif (!call)\n\t\treturn false;\n\tExpression* loop = nullptr;\n\tif (call->Type == ExpressionType::VirtualFunction)\n\t{\n\t\tauto* f = static_cast<VirtualFunctionExpression*>(call);\n\t\tif (f->Args.size() >= 2) loop = f->Args[1];\n\t}\n\telse if (call->Type == ExpressionType::GlobalFunction)\n\t{\n\t\tauto* f = static_cast<GlobalFunctionExpression*>(call);\n\t\tif (f->Args.size() >= 2) loop = f->Args[1];\n\t}\n\telse if (call->Type == ExpressionType::FinalFunction)\n\t{\n\t\tauto* f = static_cast<FinalFunctionExpression*>(call);\n\t\tif (f->Args.size() >= 2) loop = f->Args[1];\n\t}\n\telse if (call->Type == ExpressionType::NativeFunction)\n\t{\n\t\tauto* f = static_cast<NativeFunctionExpression*>(call);\n\t\tif (f->Args.size() >= 2) loop = f->Args[1];\n\t}\n\tif (!loop)\n\t\treturn false;\n\n\tauto readVar = [&](Expression* x) -> ExpressionValue\n\t{\n\t\tif (!x) return ExpressionValue::NothingValue();\n\t\tUProperty* prop = nullptr;\n\t\tvoid* data = nullptr;\n\t\tif (x->Type == ExpressionType::LocalVariable)\n\t\t{\n\t\t\tprop = static_cast<LocalVariableExpression*>(x)->Variable;\n\t\t\tdata = variables;\n\t\t}\n\t\telse if (x->Type == ExpressionType::InstanceVariable)\n\t\t{\n\t\t\tprop = static_cast<InstanceVariableExpression*>(x)->Variable;\n\t\t\tdata = self->PropertyData.Data;\n\t\t}\n\t\telse if (x->Type == ExpressionType::StringConst)\n\t\t\treturn ExpressionValue::StringValue(static_cast<StringConstExpression*>(x)->Value);\n\t\telse if (x->Type == ExpressionType::NameConst)\n\t\t\treturn ExpressionValue::NameValue(static_cast<NameConstExpression*>(x)->Value);\n\t\tif (!prop || !data || prop->ArrayDimension != 1)\n\t\t\treturn ExpressionValue::NothingValue();\n\t\treturn ExpressionValue::Variable(data, prop);\n\t};\n\n\tUObject** output = actors->Switch1Output();\n\tif (!output)\n\t\treturn false;\n\t// The iterator must write to the same variable that the loop condition reads.\n\t{\n\t\tUProperty* prop = nullptr;\n\t\tvoid* data = nullptr;\n\t\tif (loop->Type == ExpressionType::LocalVariable)\n\t\t{\n\t\t\tprop = static_cast<LocalVariableExpression*>(loop)->Variable;\n\t\t\tdata = variables;\n\t\t}\n\t\telse if (loop->Type == ExpressionType::InstanceVariable)\n\t\t{\n\t\t\tprop = static_cast<InstanceVariableExpression*>(loop)->Variable;\n\t\t\tdata = self->PropertyData.Data;\n\t\t}\n\t\tif (!prop || !data || prop->ArrayDimension != 1 || prop->ValueType != ExpressionValueType::ValueObject ||\n\t\t\t(void*)(static_cast<uint8_t*>(data) + prop->DataOffset.DataOffset) != (void*)output)\n\t\t\treturn false;\n\t}\n\n\tint side = -1;\n\tUProperty* field = nullptr;\n\tfor (int k = 0; k < 2; k++)\n\t{\n\t\tExpression* x = cmp->Args[k];\n\t\tif (!x || x->Type != ExpressionType::Context)\n\t\t\tcontinue;\n\t\tauto* c = static_cast<ContextExpression*>(x);\n\t\tif (!c->ObjectExpr || !c->ContextExpr || c->ObjectExpr->Type != loop->Type ||\n\t\t\tc->ContextExpr->Type != ExpressionType::InstanceVariable)\n\t\t\tcontinue;\n\t\tUProperty* lp = loop->Type == ExpressionType::LocalVariable ?\n\t\t\tstatic_cast<LocalVariableExpression*>(loop)->Variable : static_cast<InstanceVariableExpression*>(loop)->Variable;\n\t\tUProperty* cp = c->ObjectExpr->Type == ExpressionType::LocalVariable ?\n\t\t\tstatic_cast<LocalVariableExpression*>(c->ObjectExpr)->Variable : static_cast<InstanceVariableExpression*>(c->ObjectExpr)->Variable;\n\t\tif (lp != cp)\n\t\t\tcontinue;\n\t\tside = k;\n\t\tfield = static_cast<InstanceVariableExpression*>(c->ContextExpr)->Variable;\n\t\tbreak;\n\t}\n\tif (side < 0 || !field || field->ArrayDimension != 1)\n\t\treturn false;\n\tExpressionValueType type = idx == 254 ? ExpressionValueType::ValueName : ExpressionValueType::ValueString;\n\tif (field->ValueType != type)\n\t\treturn false;\n\tExpressionValue target = readVar(cmp->Args[1 - side]);\n\tif (target.GetType() != type)\n\t\treturn false;\n\n\tsize_t offset = field->DataOffset.DataOffset;\n\tsize_t width = idx == 254 ? sizeof(NameString) : sizeof(std::string);\n\twhile (*output)\n\t{\n\t\tUObject* actor = *output;\n\t\tif (!actor->PropertyData.Data || offset + width > actor->PropertyData.Size)\n\t\t\treturn false;\n\t\tconst void* ptr = static_cast<uint8_t*>(actor->PropertyData.Data) + offset;\n\t\tbool match;\n\t\tif (idx == 254)\n\t\t\tmatch = *static_cast<const NameString*>(ptr) == target.ToName();\n\t\telse if (idx == 124)\n\t\t\tmatch = StrTools::equals_ignore_case(*static_cast<const std::string*>(ptr), target.ToString());\n\t\telse\n\t\t\tmatch = *static_cast<const std::string*>(ptr) == target.ToString();\n\t\tif (match)\n\t\t\treturn false;\n\t\tif (!actors->Next())\n\t\t\tbreak;\n\t}\n\tnextStatement = iterator->EndStatementIndex;\n\treturn true;\n}\n#endif\n\nExpressionEvalResult Frame::Run()\n{')
edit('VM/Frame.cpp',
'\t\tcase StatementResult::Iterator:\n\t\t\tif (!result.Iter)\n\t\t\t\tThrowException("Iterator statement without an iterator in " + Object->Name.ToString() + "." + Func->Name.ToString());\n\t\t\tIterators.push_back(std::move(result.Iter));\n\t\t\tIterators.back()->StartStatementIndex = curStatementIndex + 1;\n\t\t\tIterators.back()->EndStatementIndex = Func->Code->FindStatementIndex(result.JumpAddress);\n\t\t\tif (Iterators.back()->Next())\n\t\t\t\tStatementIndex = Iterators.back()->StartStatementIndex;\n\t\t\telse\n\t\t\t\tStatementIndex = Iterators.back()->EndStatementIndex;\n\t\t\tbreak;\n',
'\t\tcase StatementResult::Iterator:\n\t\t\tif (!result.Iter)\n\t\t\t\tThrowException("Iterator statement without an iterator in " + Object->Name.ToString() + "." + Func->Name.ToString());\n\t\t\tIterators.push_back(std::move(result.Iter));\n\t\t\tIterators.back()->StartStatementIndex = curStatementIndex + 1;\n\t\t\tIterators.back()->EndStatementIndex = Func->Code->FindStatementIndex(result.JumpAddress);\n\t\t\tif (Iterators.back()->Next())\n\t\t\t{\n\t\t\t\tStatementIndex = Iterators.back()->StartStatementIndex;\n#if defined(FLIPENDO_SWITCH1)\n\t\t\t\tif (engine->LaunchInfo.IsHarryPotter2())\n\t\t\t\t\tSwitch1FastActorSearch(Iterators.back().get(), statement, Func, Object, Variables, StatementIndex);\n#endif\n\t\t\t}\n\t\t\telse\n\t\t\t\tStatementIndex = Iterators.back()->EndStatementIndex;\n\t\t\tbreak;\n')
edit('Packages/Engine/Resources/Level/ULevel.cpp',
'\t\t\tint limit = std::max(6, (int)(switch1PickupSpread.previous * 1.35f) + 3);\n\t\t\tif (switch1PickupSpread.ran >= limit && total < interval * 2.0f)\n',
'\t\t\tint limit = std::max(6, (int)(switch1PickupSpread.previous * 1.35f) + 3);\n\t\t\tif (switch1PickupSpread.ran >= limit && total < interval * 4.0f)\n')

# Cache the cutscene directory and record slow dynamic loads.
edit('Package/PackageManager.cpp',
'\t\t\tif (!intFile)\n\t\t\t{\n\t\t\t\t// Check the System path\n\t\t\t\tconst auto localizedPath = File::find_ignoring_case(gameSystemFolderPath / localizedFileName);\n',
'#if defined(FLIPENDO_SWITCH1)\n\t\t\t// HP2 reads each cutscene from system/cutscenes. List that folder once\n\t\t\t// instead of probing every path component for every cutscene.\n\t\t\tif (!intFile && launchInfo.IsHarryPotter2())\n\t\t\t{\n\t\t\t\tstd::string requested = convert_path_separators(packageName.ToString()).generic_string();\n\t\t\t\tif (requested.size() > 10 && StrTools::equals_ignore_case(requested.substr(0, 10), "cutscenes/") &&\n\t\t\t\t\trequested.find(\'/\', 10) == std::string::npos)\n\t\t\t\t{\n\t\t\t\t\tstatic std::string cachedSystem;\n\t\t\t\t\tstatic std::unordered_map<std::string, std::string> cutsceneFiles;\n\t\t\t\t\tauto lower = [](std::string v)\n\t\t\t\t\t{\n\t\t\t\t\t\tfor (char& c : v)\n\t\t\t\t\t\t\tif (c >= \'A\' && c <= \'Z\') c = (char)(c - \'A\' + \'a\');\n\t\t\t\t\t\treturn v;\n\t\t\t\t\t};\n\t\t\t\t\tif (cachedSystem != gameSystemFolderPath.string())\n\t\t\t\t\t{\n\t\t\t\t\t\tcutsceneFiles.clear();\n\t\t\t\t\t\tcachedSystem = gameSystemFolderPath.string();\n\t\t\t\t\t\tfs::path folder = File::find_ignoring_case(gameSystemFolderPath / "cutscenes");\n\t\t\t\t\t\tstd::error_code ec;\n\t\t\t\t\t\tfor (fs::directory_iterator it(folder, ec), end; !ec && it != end; it.increment(ec))\n\t\t\t\t\t\t\tcutsceneFiles.emplace(lower(it->path().filename().string()), it->path().string());\n\t\t\t\t\t}\n\t\t\t\t\tstd::string base = requested.substr(10);\n\t\t\t\t\tauto found = cutsceneFiles.find(lower(base + "." + languageExtension));\n\t\t\t\t\tif (found == cutsceneFiles.end())\n\t\t\t\t\t\tfound = cutsceneFiles.find(lower(base + ".int"));\n\t\t\t\t\tif (found != cutsceneFiles.end())\n\t\t\t\t\t\tintFile = std::make_shared<IniFile>(found->second);\n\t\t\t\t}\n\t\t\t}\n#endif\n\t\t\tif (!intFile)\n\t\t\t{\n\t\t\t\t// Check the System path\n\t\t\t\tconst auto localizedPath = File::find_ignoring_case(gameSystemFolderPath / localizedFileName);\n')
edit('Package/PackageManager.cpp',
'#include "Utils/StrTools.h"\n',
'#include "Utils/StrTools.h"\n#if defined(FLIPENDO_SWITCH1)\n#include <unordered_map>\n#include <chrono>\n#include <surrealwidgets/switch_startup_log.h>\n#endif\n')
edit('Native/NObject.cpp',
'void NObject::DynamicLoadObject(const std::string& ObjectName, UObject* ObjectClass, std::optional<bool> MayFail, UObject*& ReturnValue)\n{\n',
'void NObject::DynamicLoadObject(const std::string& ObjectName, UObject* ObjectClass, std::optional<bool> MayFail, UObject*& ReturnValue)\n{\n#if defined(FLIPENDO_SWITCH1)\n\tstruct SlowLoad\n\t{\n\t\tconst std::string& name;\n\t\tstd::chrono::steady_clock::time_point start = std::chrono::steady_clock::now();\n\t\t~SlowLoad()\n\t\t{\n\t\t\tdouble ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();\n\t\t\tif (ms >= 5.0)\n\t\t\t\tSwitchStartupLog("slow load %.1f ms %s", ms, name.c_str());\n\t\t}\n\t} slowLoad{ ObjectName };\n#endif\n')
edit('Native/NObject.cpp',
'#include "Precomp.h"',
'#include "Precomp.h"\n#if defined(FLIPENDO_SWITCH1)\n#include <chrono>\n#include <surrealwidgets/switch_startup_log.h>\n#endif')

edit('Engine.cpp',
'\tdouble ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();\n\tSwitchStartupLog("preload cutscenes n=%d ms=%.1f", count, ms);',
'\tif (count > 0)\n\t{\n\t\tauto dialogStart = std::chrono::steady_clock::now();\n\t\ttry\n\t\t{\n\t\t\tengine->packages->GetPackage(NameString("AllDialog"));\n\t\t}\n\t\tcatch (const std::exception&)\n\t\t{\n\t\t}\n\t\tSwitchStartupLog("preload dialogue ms=%.1f", std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - dialogStart).count());\n\t}\n\tdouble ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();\n\tSwitchStartupLog("preload cutscenes n=%d ms=%.1f", count, ms);')

# Camera changes reveal many actors at once. Skip light traces whose results are unused.
edit('Render/VisibleMesh.cpp', '\tengine->Level->Light.UpdateLightList(actor);', "#if defined(FLIPENDO_SWITCH1)\n\t// HP skeletal meshes calculate their own lighting in KW::SetupMeshLighting.\n\t// Keep the old light list only if a non-skeletal weapon uses the owner's lighting.\n\tbool switch1NeedsLightList = true;\n\tif (engine->LaunchInfo.IsKnowWonder() && UObject::TryCast<USkeletalMesh>(mesh))\n\t{\n\t\tswitch1NeedsLightList = false;\n\t\tif (UPawn* pawn = UObject::TryCast<UPawn>(actor))\n\t\t{\n\t\t\tUWeapon* weapon = pawn->Weapon();\n\t\t\tUMesh* weaponMesh = weapon ? weapon->ThirdPersonMesh() : nullptr;\n\t\t\tif (weaponMesh && !weapon->bHidden() && !UObject::TryCast<USkeletalMesh>(weaponMesh))\n\t\t\t\tswitch1NeedsLightList = true;\n\t\t}\n\t}\n\tif (switch1NeedsLightList)\n\t\tengine->Level->Light.UpdateLightList(actor);\n#else\n\tengine->Level->Light.UpdateLightList(actor);\n#endif")
edit('Render/VisibleBrush.cpp', '\tengine->Level->Light.UpdateLightList(mover);', '#if defined(FLIPENDO_SWITCH1)\n\t// Only dynamic movers without KnowWonder lighting read this list.\n\tif (!engine->LaunchInfo.IsKnowWonder() && mover->bDynamicLightMover())\n\t\tengine->Level->Light.UpdateLightList(mover);\n#else\n\tengine->Level->Light.UpdateLightList(mover);\n#endif')

# Spread pickups and decorations more evenly during HP2 cutscenes.
edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\t\tif (name.find("cutscene") != std::string::npos || name.find("cutscript") != std::string::npos ||', '\t\t\tif (name == "cutscript")\n\t\t\t{\n\t\t\t\tkind = 6;\n\t\t\t\tbreak;\n\t\t\t}\n\t\t\tif (name.find("cutscene") != std::string::npos || name.find("cutscript") != std::string::npos ||')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\tSwitch1Spread switch1PickupSpread;\n', '\tSwitch1Spread switch1PickupSpread;\n\tbool switch1CutsceneSeen = false;\n\tbool switch1CutsceneActive = false;\n')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\tif (Switch1Classify(actor) == 1 && actor->Switch1PendingTick == 0.0f)\n\t\t\treturn true;', '\t\tif (Switch1Classify(actor) == 6)\n\t\t{\n\t\t\tstatic const NameString running("Running");\n\t\t\tif (level == engine->Level && !actor->bDeleteMe() && actor->GetStateName() == running)\n\t\t\t\tswitch1CutsceneSeen = true;\n\t\t\tif (actor->Switch1PendingTick == 0.0f)\n\t\t\t\treturn true;\n\t\t}\n\t\tif (Switch1Classify(actor) == 1 && actor->Switch1PendingTick == 0.0f)\n\t\t\treturn true;')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\tif (interval <= 0.0f || elapsed <= 0.0f)\n\t\t{\n\t\t\telapsed += actor->Switch1PendingTick;', '\t\tif (kind == 2 && interval > 0.0f && switch1CutsceneActive && engine->LaunchInfo.IsHarryPotter2())\n\t\t{\n\t\t\tbool visible = engine->render->FrameCounter - actor->Switch1VisibleFrame <= 8;\n\t\t\tvec3 c = actor->Location() - engine->CameraLocation;\n\t\t\tfloat minimum = !visible ? 1.0f / 6.0f : (dot(c, c) > 600.0f * 600.0f ? 1.0f / 12.0f : 1.0f / 20.0f);\n\t\t\tinterval = std::max(interval, minimum);\n\t\t}\n\t\tif (interval <= 0.0f || elapsed <= 0.0f)\n\t\t{\n\t\t\telapsed += actor->Switch1PendingTick;')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\t\tint limit = std::max(6, (int)(switch1PickupSpread.previous * 1.35f) + 3);\n\t\t\tif (switch1PickupSpread.ran >= limit && total < interval * 4.0f)', '\t\t\tint limit = std::max(6, (int)(switch1PickupSpread.previous * 1.35f) + 3);\n\t\t\tif (switch1CutsceneActive && engine->LaunchInfo.IsHarryPotter2())\n\t\t\t\tlimit = std::min(limit, 20);\n\t\t\tif (switch1PickupSpread.ran >= limit && total < interval * 4.0f)')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\tswitch1PickupSpread.previous = switch1PickupSpread.expected;\n\t\tswitch1PickupSpread.expected = 0.0f;\n\t\tswitch1PickupSpread.ran = 0;', '\t\tswitch1PickupSpread.previous = switch1PickupSpread.expected;\n\t\tswitch1PickupSpread.expected = 0.0f;\n\t\tswitch1PickupSpread.ran = 0;\n\t\tswitch1CutsceneActive = switch1CutsceneSeen;\n\t\tswitch1CutsceneSeen = false;')

# Load and decode dialogue for the current level's enabled cutscenes while the level loads.
edit('Engine.cpp', '\t\tSwitchStartupLog("preload dialogue ms=%.1f", std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - dialogStart).count());\n\t}', '\t\ttry\n\t\t{\n\t\t\tPackage* dialog = engine->packages->GetPackage(NameString("AllDialog"));\n\t\t\tint sounds = 0;\n\t\t\tsize_t decoded = 0;\n\t\t\tif (dialog)\n\t\t\t{\n\t\t\t\tstatic const NameString cutscene("CutScene"), fileName("FileName"), enabledName("bInCurrentGameState"), soundName("Sound");\n\t\t\t\tstd::set<std::string> seen;\n\t\t\t\tfor (UActor* actor : level->Actors)\n\t\t\t\t{\n\t\t\t\t\tif (!actor || !actor->Class || actor->bDeleteMe() || !actor->IsA(cutscene))\n\t\t\t\t\t\tcontinue;\n\t\t\t\t\tstd::string file;\n\t\t\t\t\tbool enabled = true;\n\t\t\t\t\tfor (UProperty* prop : actor->Class->Properties)\n\t\t\t\t\t{\n\t\t\t\t\t\tif (prop->Name == fileName && prop->ValueType == ExpressionValueType::ValueString && prop->ArrayDimension == 1)\n\t\t\t\t\t\t\tfile = *static_cast<const std::string*>(actor->GetProperty(prop));\n\t\t\t\t\t\telse if (prop->Name == enabledName && prop->ValueType == ExpressionValueType::ValueBool)\n\t\t\t\t\t\t\tenabled = (bool)actor->BoolValue(prop->DataOffset);\n\t\t\t\t\t}\n\t\t\t\t\tif (file.empty() || !enabled)\n\t\t\t\t\t\tcontinue;\n\t\t\t\t\tNameString packageName("Cutscenes\\\\" + file);\n\t\t\t\t\tfor (int thread = 0; thread < 20; thread++)\n\t\t\t\t\t{\n\t\t\t\t\t\tNameString section("Thread_" + std::to_string(thread));\n\t\t\t\t\t\tfor (int line = 0; line < 1000; line++)\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\tstd::string text = engine->packages->Localize(packageName, section, NameString("line_" + std::to_string(line)));\n\t\t\t\t\t\t\tif (text.empty())\n\t\t\t\t\t\t\t\tbreak;\n\t\t\t\t\t\t\tstd::istringstream words(text);\n\t\t\t\t\t\t\tstd::string subject, action, id;\n\t\t\t\t\t\t\tif (!(words >> subject >> action >> id))\n\t\t\t\t\t\t\t\tcontinue;\n\t\t\t\t\t\t\tfor (char& c : action)\n\t\t\t\t\t\t\t\tif (c >= \'A\' && c <= \'Z\') c = (char)(c - \'A\' + \'a\');\n\t\t\t\t\t\t\tif (action != "talk" && action != "say")\n\t\t\t\t\t\t\t\tcontinue;\n\t\t\t\t\t\t\tsize_t star = id.find(\'*\');\n\t\t\t\t\t\t\tif (star != std::string::npos)\n\t\t\t\t\t\t\t\tid.resize(star);\n\t\t\t\t\t\t\tif (id.empty() || !seen.insert(id).second)\n\t\t\t\t\t\t\t\tcontinue;\n\t\t\t\t\t\t\tNameString idName(id);\n\t\t\t\t\t\t\tif (dialog->FindObjectReference(soundName, idName, {}, true) == 0)\n\t\t\t\t\t\t\t\tcontinue;\n\t\t\t\t\t\t\tUSound* sound = UObject::TryCast<USound>(dialog->GetUObject(soundName, idName));\n\t\t\t\t\t\t\tif (!sound)\n\t\t\t\t\t\t\t\tcontinue;\n\t\t\t\t\t\t\tsound->LoadNow();\n\t\t\t\t\t\t\ttry\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tsound->CheckSoundSamples();\n\t\t\t\t\t\t\t\tdecoded += sound->samples.size() * sizeof(float);\n\t\t\t\t\t\t\t\tsounds++;\n\t\t\t\t\t\t\t}\n\t\t\t\t\t\t\tcatch (const std::exception&)\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t}\n\t\t\t\t\t\t\tif (decoded >= 32 * 1024 * 1024)\n\t\t\t\t\t\t\t\tbreak;\n\t\t\t\t\t\t}\n\t\t\t\t\t\tif (decoded >= 32 * 1024 * 1024)\n\t\t\t\t\t\t\tbreak;\n\t\t\t\t\t}\n\t\t\t\t\tif (decoded >= 32 * 1024 * 1024)\n\t\t\t\t\t\tbreak;\n\t\t\t\t}\n\t\t\t}\n\t\t\tSwitchStartupLog("preload dialogue sounds n=%d kb=%d", sounds, (int)(decoded / 1024));\n\t\t}\n\t\tcatch (const std::exception&)\n\t\t{\n\t\t}\n\t\tSwitchStartupLog("preload dialogue ms=%.1f", std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - dialogStart).count());\n\t}')

edit('Engine.cpp', '#include <chrono>', '#include <chrono>\n#include <sstream>')

# Distribute reduced-rate cutscene updates.



edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\tif (kind == 2 && interval > 0.0f && switch1CutsceneActive && engine->LaunchInfo.IsHarryPotter2())\n\t\t{\n\t\t\tbool visible = engine->render->FrameCounter - actor->Switch1VisibleFrame <= 8;\n\t\t\tvec3 c = actor->Location() - engine->CameraLocation;\n\t\t\tfloat minimum = !visible ? 1.0f / 6.0f : (dot(c, c) > 600.0f * 600.0f ? 1.0f / 12.0f : 1.0f / 20.0f);\n\t\t\tinterval = std::max(interval, minimum);\n\t\t}', '\t\tif (kind == 2 && switch1CutsceneActive && engine->LaunchInfo.IsHarryPotter2() &&\n\t\t\tactor != player && actor != engine->CameraActor && !actor->bAlwaysTick() &&\n\t\t\tactor->Owner() != player && actor->ActorBase() != player && player->ActorBase() != actor &&\n\t\t\tactor->Physics() != PHYS_Interpolating && actor->Physics() != PHYS_Projectile &&\n\t\t\tactor->Physics() != PHYS_MovingBrush && actor->BasedActors.empty())\n\t\t{\n\t\t\tbool visible = engine->render->FrameCounter - actor->Switch1VisibleFrame <= 8;\n\t\t\tvec3 c = actor->Location() - engine->CameraLocation;\n\t\t\tfloat d2 = dot(c, c);\n\t\t\tfloat minimum = !visible ? 1.0f / 6.0f : (d2 > 600.0f * 600.0f ? 1.0f / 12.0f : (d2 > 200.0f * 200.0f ? 1.0f / 20.0f : 0.0f));\n\t\t\tinterval = std::max(interval, minimum);\n\t\t}\n\t\tif (kind == 4 && switch1CutsceneActive && engine->LaunchInfo.IsHarryPotter2() &&\n\t\t\tactor != player && actor != engine->CameraActor && !actor->bAlwaysTick() &&\n\t\t\tactor->Owner() != player && actor->ActorBase() != player && player->ActorBase() != actor &&\n\t\t\tactor->Physics() == PHYS_None && actor->BasedActors.empty())\n\t\t{\n\t\t\tbool visible = engine->render->FrameCounter - actor->Switch1VisibleFrame <= 8;\n\t\t\tinterval = std::max(interval, visible ? 1.0f / 30.0f : 1.0f / 10.0f);\n\t\t}')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\t\tif (switch1PickupSpread.ran >= limit && total < interval * 4.0f)\n\t\t\t{\n\t\t\t\tactor->Switch1PendingTick = total;\n\t\t\t\treturn false;\n\t\t\t}', '\t\t\tfloat maxDelay = interval * 4.0f;\n\t\t\tif (switch1CutsceneActive && engine->LaunchInfo.IsHarryPotter2())\n\t\t\t\tmaxDelay = std::max(maxDelay, 0.75f);\n\t\t\tif (switch1PickupSpread.ran >= limit && total < maxDelay)\n\t\t\t{\n\t\t\t\tactor->Switch1PendingTick = total;\n\t\t\t\treturn false;\n\t\t\t}')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\tactor->Switch1PendingTick = 0.0f;\n\t\telapsed = total;\n\t\treturn true;\n\t}\n}\n#endif', '\t\t// Lights often update together. Spread them during cutscenes as well.\n\t\tif (kind == 4 && switch1CutsceneActive && engine->LaunchInfo.IsHarryPotter2())\n\t\t{\n\t\t\tswitch1LightSpread.expected += std::min(1.0f, elapsed / interval);\n\t\t\tint limit = std::max(20, (int)(switch1LightSpread.previous * 1.35f) + 10);\n\t\t\tif (switch1LightSpread.ran >= limit && total < std::max(interval * 4.0f, 0.75f))\n\t\t\t{\n\t\t\t\tactor->Switch1PendingTick = total;\n\t\t\t\treturn false;\n\t\t\t}\n\t\t\tswitch1LightSpread.ran++;\n\t\t}\n\t\tactor->Switch1PendingTick = 0.0f;\n\t\telapsed = total;\n\t\treturn true;\n\t}\n}\n#endif')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\tSwitch1Spread switch1PickupSpread;\n', '\tSwitch1Spread switch1PickupSpread;\n\tSwitch1Spread switch1LightSpread;\n')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\tswitch1CutsceneActive = switch1CutsceneSeen;\n\t\tswitch1CutsceneSeen = false;', '\t\tswitch1LightSpread.previous = switch1LightSpread.expected;\n\t\tswitch1LightSpread.expected = 0.0f;\n\t\tswitch1LightSpread.ran = 0;\n\t\tswitch1CutsceneActive = switch1CutsceneSeen;\n\t\tswitch1CutsceneSeen = false;')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\t\tif (name == "cutscript")\n', '\t\t\tif (name == "cutscript" || name == "cutscriptdisk" || name == "cutscene")\n')

edit('Packages/Engine/Resources/USound.cpp', '// Loads sound samples if they are not already loaded\nvoid USound::CheckSoundSamples()\n{', '#if defined(FLIPENDO_SWITCH1)\n#include <thread>\n#include <mutex>\n#include <condition_variable>\n#include <deque>\n#include <vector>\n#include <memory>\n#include <atomic>\n\nnamespace\n{\nstruct Switch1DecodeJob\n{\n int format = 0; // 1 wav, 2 mp3, 3 XA\n Array<uint8_t> data;\n uint32_t values[5] = {};\n Array<float> samples;\n float duration = 0;\n int frequency = 0;\n int channels = 0;\n AudioLoopInfo loop;\n bool running = false;\n bool done = false;\n bool failed = false;\n bool canceled = false;\n};\n\nstruct Switch1PendingSound\n{\n std::unique_ptr<GCRoot<USound>> root;\n std::shared_ptr<Switch1DecodeJob> job;\n};\n\nstruct Switch1Decoder\n{\n std::mutex mutex;\n std::condition_variable changed;\n std::deque<std::shared_ptr<Switch1DecodeJob>> queue;\n std::vector<Switch1PendingSound> pending; // main thread only\n std::thread thread;\n};\n\nSwitch1Decoder* switch1Decoder = nullptr;\n\nvoid Switch1Decode(Switch1DecodeJob& job)\n{\n try\n {\n  std::unique_ptr<AudioSource> source;\n  if (job.format == 1)\n   source = AudioSource::CreateWav(std::move(job.data));\n  else if (job.format == 2)\n   source = AudioSource::CreateMp3(std::move(job.data));\n  else\n   source = AudioSource::CreateWav(HP2::DecodeXA(job.data, job.values[1], job.values[3], job.values[4]));\n\n  int expected = source->GetSamples();\n  int channels = source->GetChannels();\n  if (expected > 0 && channels > 0 && (size_t)expected * channels <= 16 * 1024 * 1024)\n   job.samples.reserve((size_t)expected * channels + 4096);\n  const size_t chunk = 4096;\n  for (;;)\n  {\n   size_t filled = job.samples.size();\n   job.samples.resize(filled + chunk);\n   size_t got = source->ReadSamples(job.samples.data() + filled, chunk);\n   job.samples.resize(filled + got);\n   if (got < chunk)\n    break;\n  }\n  job.frequency = source->GetFrequency();\n  job.channels = source->GetChannels();\n  int channelCount = job.channels > 0 ? job.channels : 1;\n  job.duration = (job.samples.size() / (float)channelCount) / (float)job.frequency;\n  job.loop.Looped = source->bIsLooped;\n  job.loop.LoopStart = source->loopStart;\n  job.loop.LoopEnd = source->loopEnd;\n }\n catch (...)\n {\n  job.failed = true;\n }\n job.data.clear();\n}\n\nvoid Switch1PublishSound(size_t index)\n{\n Switch1Decoder* d = switch1Decoder;\n Switch1PendingSound item = std::move(d->pending[index]);\n d->pending.erase(d->pending.begin() + index);\n USound* sound = item.root->get();\n auto& job = *item.job;\n if (job.failed || sound->samples.size() > 0)\n  return;\n sound->samples = std::move(job.samples);\n sound->frequency = job.frequency;\n sound->channels = job.channels;\n sound->duration = job.duration;\n sound->loopInfo = job.loop;\n sound->Switch1RegisterDecoded();\n}\n\nsize_t Switch1FindSound(USound* sound)\n{\n if (switch1Decoder)\n  for (size_t i = 0; i < switch1Decoder->pending.size(); i++)\n   if (switch1Decoder->pending[i].root->get() == sound)\n    return i;\n return (size_t)-1;\n}\n\nvoid Switch1DiscardSound(USound* sound)\n{\n size_t i = Switch1FindSound(sound);\n if (i == (size_t)-1)\n  return;\n {\n  std::lock_guard<std::mutex> lock(switch1Decoder->mutex);\n  switch1Decoder->pending[i].job->canceled = true;\n }\n switch1Decoder->pending.erase(switch1Decoder->pending.begin() + i);\n}\n}\n\nbool Switch1QueueSoundDecode(USound* sound)\n{\n if (!sound || sound->samples.size() > 0)\n  return false;\n if (Switch1FindSound(sound) != (size_t)-1)\n  return true;\n int format = 0;\n if (sound->Format == "wav") format = 1;\n else if (sound->Format == "mp3" || sound->Format == "mp2") format = 2;\n else if (sound->Format == "XA" && engine->LaunchInfo.IsHarryPotter2()) format = 3;\n if (!format)\n  return false;\n try\n {\n  if (!switch1Decoder)\n  {\n   Switch1Decoder* d = new Switch1Decoder();\n   try\n   {\n    d->thread = std::thread([d]()\n    {\n     for (;;)\n     {\n      std::unique_lock<std::mutex> lock(d->mutex);\n      d->changed.wait(lock, [d]() { return !d->queue.empty(); });\n      auto job = d->queue.front();\n      d->queue.pop_front();\n      if (job->canceled)\n       continue;\n      job->running = true;\n      lock.unlock();\n      Switch1Decode(*job);\n      lock.lock();\n      job->running = false;\n      job->done = true;\n      d->changed.notify_all();\n     }\n    });\n   }\n   catch (...)\n   {\n    delete d;\n    throw;\n   }\n   switch1Decoder = d;\n  }\n  auto job = std::make_shared<Switch1DecodeJob>();\n  job->format = format;\n  job->data = sound->Data;\n  for (int i = 0; i < 5; i++)\n   job->values[i] = sound->HP2Values[i];\n  Switch1PendingSound item;\n  item.root = std::make_unique<GCRoot<USound>>(sound);\n  item.job = job;\n  switch1Decoder->pending.push_back(std::move(item));\n  {\n   std::lock_guard<std::mutex> lock(switch1Decoder->mutex);\n   switch1Decoder->queue.push_back(job);\n  }\n  switch1Decoder->changed.notify_all();\n  return true;\n }\n catch (...)\n {\n  Switch1DiscardSound(sound);\n  return false;\n }\n}\n\nvoid Switch1PollSoundDecode()\n{\n if (!switch1Decoder || switch1Decoder->pending.empty())\n  return;\n size_t index = (size_t)-1;\n {\n  std::lock_guard<std::mutex> lock(switch1Decoder->mutex);\n  for (size_t i = 0; i < switch1Decoder->pending.size(); i++)\n  {\n   if (switch1Decoder->pending[i].job->done)\n   {\n    index = i;\n    break;\n   }\n  }\n }\n if (index != (size_t)-1)\n {\n  try { Switch1PublishSound(index); }\n  catch (const std::exception&) {}\n }\n}\n\nvoid Switch1CancelSoundDecode()\n{\n if (!switch1Decoder)\n  return;\n {\n  std::lock_guard<std::mutex> lock(switch1Decoder->mutex);\n  for (auto& item : switch1Decoder->pending)\n   item.job->canceled = true;\n  switch1Decoder->queue.clear();\n }\n switch1Decoder->pending.clear();\n}\n\nstatic void Switch1FinishSoundDecode(USound* sound)\n{\n size_t i = Switch1FindSound(sound);\n if (i == (size_t)-1)\n  return;\n auto job = switch1Decoder->pending[i].job;\n {\n  std::unique_lock<std::mutex> lock(switch1Decoder->mutex);\n  if (job->running)\n   switch1Decoder->changed.wait(lock, [&]() { return job->done; });\n  if (!job->done)\n  {\n   // The game needs this sound before the worker reached it. Decode it now.\n   job->canceled = true;\n   lock.unlock();\n   Switch1DiscardSound(sound);\n   return;\n  }\n }\n Switch1PublishSound(i);\n}\n#endif\n\n// Loads sound samples if they are not already loaded\nvoid USound::CheckSoundSamples()\n{\n#if defined(FLIPENDO_SWITCH1)\n\tif (switch1Decoder && !switch1Decoder->pending.empty())\n\t\tSwitch1FinishSoundDecode(this);\n#endif')

edit('Packages/Engine/Resources/USound.cpp', 'void USound::Load(ObjectStream* stream)\n{', '#if defined(FLIPENDO_SWITCH1)\nstatic void Switch1DiscardLoadedSound(USound* sound);\n#endif\nvoid USound::Load(ObjectStream* stream)\n{\n#if defined(FLIPENDO_SWITCH1)\n\tSwitch1DiscardLoadedSound(this);\n#endif')

edit('Packages/Engine/Resources/USound.cpp', 'float USound::GetDuration()', '#if defined(FLIPENDO_SWITCH1)\nstatic void Switch1DiscardLoadedSound(USound* sound)\n{\n\tSwitch1DiscardSound(sound);\n}\n#endif\n\nfloat USound::GetDuration()')

edit('Engine.cpp', '\t\t\t\t\t\t\ttry\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tsound->CheckSoundSamples();\n\t\t\t\t\t\t\t\tdecoded += sound->samples.size() * sizeof(float);\n\t\t\t\t\t\t\t\tsounds++;\n\t\t\t\t\t\t\t}', '\t\t\t\t\t\t\ttry\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tif (Switch1QueueSoundDecode(sound))\n\t\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\t\tif (sound->Format == "XA")\n\t\t\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\t\t\tsize_t n = sound->HP2Values[1] ? sound->HP2Values[1] : sound->Data.size() / 15 * 28;\n\t\t\t\t\t\t\t\t\t\tdecoded += n * sizeof(float);\n\t\t\t\t\t\t\t\t\t}\n\t\t\t\t\t\t\t\t\telse if (sound->Format == "wav")\n\t\t\t\t\t\t\t\t\t\tdecoded += sound->Data.size() * 2;\n\t\t\t\t\t\t\t\t\telse\n\t\t\t\t\t\t\t\t\t\tdecoded += sound->Data.size() * 16;\n\t\t\t\t\t\t\t\t}\n\t\t\t\t\t\t\t\telse\n\t\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\t\tsound->CheckSoundSamples();\n\t\t\t\t\t\t\t\t\tdecoded += sound->samples.size() * sizeof(float);\n\t\t\t\t\t\t\t\t}\n\t\t\t\t\t\t\t\tsounds++;\n\t\t\t\t\t\t\t}')

edit('Engine.cpp', '#if defined(FLIPENDO_SWITCH1)\nstatic void Switch1PreloadCutscenes(ULevel* level)', '#if defined(FLIPENDO_SWITCH1)\nbool Switch1QueueSoundDecode(USound* sound);\nvoid Switch1CancelSoundDecode();\nstatic void Switch1PreloadCutscenes(ULevel* level)')

edit('Engine.cpp', 'void Engine::UnloadMap()\n{', '#if defined(FLIPENDO_SWITCH1)\nvoid Switch1CancelSoundDecode();\n#endif\nvoid Engine::UnloadMap()\n{\n#if defined(FLIPENDO_SWITCH1)\n\tSwitch1CancelSoundDecode();\n#endif')

edit('Render/RenderSubsystem.cpp', 'void RenderSubsystem::DrawGame(float levelTimeElapsed)\n{', '#if defined(FLIPENDO_SWITCH1)\nvoid Switch1PollSoundDecode();\n#endif\nvoid RenderSubsystem::DrawGame(float levelTimeElapsed)\n{\n#if defined(FLIPENDO_SWITCH1)\n\tSwitch1PollSoundDecode();\n#endif')

edit('Engine.cpp', 'Engine::~Engine()\n{', '#if defined(FLIPENDO_SWITCH1)\nvoid Switch1CancelSoundDecode();\n#endif\nEngine::~Engine()\n{\n#if defined(FLIPENDO_SWITCH1)\n\tSwitch1CancelSoundDecode();\n#endif')

edit('VM/Frame.cpp', '\t\t\t\t\targs[2].GetType() == ExpressionValueType::ValueInt &&\n', '\t\t\t\t\t(args[2].GetType() == ExpressionValueType::ValueInt || args[2].GetType() == ExpressionValueType::ValueByte) &&\n')

edit('VM/Frame.cpp', '\t\treturn CallNative(func, instance, args);\n\t}', '#if defined(FLIPENDO_SWITCH1)\n\t\tif (func->NativeFuncIndex != 0 && args.size() > 0)\n\t\t{\n\t\t\tswitch (func->NativeFuncIndex)\n\t\t\t{\n\t\t\tcase 112:\n\t\t\t\tif (args.size() == 2 && args[0].GetType() == ExpressionValueType::ValueString &&\n\t\t\t\t\targs[1].GetType() == ExpressionValueType::ValueString)\n\t\t\t\t{\n\t\t\t\t\tstatic const NameString n("Concat_StrStr");\n\t\t\t\t\tif (func->Name == n)\n\t\t\t\t\t\treturn ExpressionValue::StringValue(args[0].ToString() + args[1].ToString());\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\tcase 125:\n\t\t\t\tif (args.size() == 1 && args[0].GetType() == ExpressionValueType::ValueString)\n\t\t\t\t{\n\t\t\t\t\tstatic const NameString n("Len");\n\t\t\t\t\tif (func->Name == n)\n\t\t\t\t\t\treturn ExpressionValue::IntValue((int)args[0].ToString().size());\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\tcase 126:\n\t\t\t\tif (args.size() == 2 && args[0].GetType() == ExpressionValueType::ValueString &&\n\t\t\t\t\targs[1].GetType() == ExpressionValueType::ValueString)\n\t\t\t\t{\n\t\t\t\t\tstatic const NameString n("InStr");\n\t\t\t\t\tif (func->Name == n)\n\t\t\t\t\t{\n\t\t\t\t\t\tauto pos = args[0].ToString().find(args[1].ToString());\n\t\t\t\t\t\treturn ExpressionValue::IntValue(pos != std::string::npos ? (int)pos : -1);\n\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\tcase 127:\n\t\t\t\tif ((args.size() == 2 || args.size() == 3) && args[0].GetType() == ExpressionValueType::ValueString)\n\t\t\t\t{\n\t\t\t\t\tauto isInt = [](const ExpressionValue& v) {\n\t\t\t\t\t\treturn v.GetType() == ExpressionValueType::ValueInt || v.GetType() == ExpressionValueType::ValueByte;\n\t\t\t\t\t};\n\t\t\t\t\tstatic const NameString n("Mid");\n\t\t\t\t\tif (func->Name == n && isInt(args[1]) &&\n\t\t\t\t\t\t(args.size() == 2 || isInt(args[2]) || args[2].GetType() == ExpressionValueType::Nothing))\n\t\t\t\t\t{\n\t\t\t\t\t\tconst std::string& str = args[0].ToString();\n\t\t\t\t\t\tint size = (int)str.size();\n\t\t\t\t\t\tint start = args[1].ToInt();\n\t\t\t\t\t\tint length = args.size() == 3 && args[2].GetType() != ExpressionValueType::Nothing ? args[2].ToInt() : size;\n\t\t\t\t\t\tint end = start + length;\n\t\t\t\t\t\tstart = clamp(start, 0, size);\n\t\t\t\t\t\tend = clamp(end, start, size);\n\t\t\t\t\t\treturn ExpressionValue::StringValue(str.substr(start, end - start));\n\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\tcase 165:\n\t\t\t\tif (args.size() == 1 && args[0].GetType() == ExpressionValueType::ValueInt && args[0].IsVariable())\n\t\t\t\t{\n\t\t\t\t\tstatic const NameString n("AddAdd_Int");\n\t\t\t\t\tif (func->Name == n)\n\t\t\t\t\t{\n\t\t\t\t\t\tint value = args[0].ToInt();\n\t\t\t\t\t\targs[0].Store(ExpressionValue::IntValue(value + 1));\n\t\t\t\t\t\treturn ExpressionValue::IntValue(value);\n\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\tcase 152: case 153:\n\t\t\t\tif (args.size() == 2 && args[0].GetType() == ExpressionValueType::ValueInt &&\n\t\t\t\t\targs[1].GetType() == ExpressionValueType::ValueInt)\n\t\t\t\t{\n\t\t\t\t\tstatic const NameString le("LessEqual_IntInt"), ge("GreaterEqual_IntInt");\n\t\t\t\t\tif (func->Name == le) return ExpressionValue::BoolValue(args[0].ToInt() <= args[1].ToInt());\n\t\t\t\t\tif (func->Name == ge) return ExpressionValue::BoolValue(args[0].ToInt() >= args[1].ToInt());\n\t\t\t\t}\n\t\t\t\tbreak;\n\t\t\t}\n\t\t}\n#endif\n\t\treturn CallNative(func, instance, args);\n\t}')

edit('VM/Frame.cpp', '\t\t// While a singular function runs on an object, every singular call on that object is skipped:', '#if defined(FLIPENDO_SWITCH1)\n\t\tstatic const NameString findSubjectName("FindCutSubject");\n\t\tif (func->Name == findSubjectName && func->StructParent && args.size() == 1 &&\n\t\t\targs[0].GetType() == ExpressionValueType::ValueString && engine->LaunchInfo.IsHarryPotter2() &&\n\t\t\tFrame::Traces.empty() && Frame::Breakpoints.empty())\n\t\t{\n\t\t\tstatic const NameString cutScript("CutScript"), capturedName("aCapturedActors"), cutName("CutName");\n\t\t\tconst std::string& subject = args[0].ToString();\n\t\t\tif (func->StructParent->Name == cutScript && !StrTools::equals_ignore_case(subject, "baseCam"))\n\t\t\t{\n\t\t\t\tstruct Entry\n\t\t\t\t{\n\t\t\t\t\tUClass* cls = nullptr;\n\t\t\t\t\tunsigned generation = 0;\n\t\t\t\t\tUProperty* prop = nullptr;\n\t\t\t\t};\n\t\t\t\tstatic Entry capturedCache, cutCache[64];\n\t\t\t\tauto lookup = [](UObject* obj, const NameString& name, Entry& entry) -> UProperty*\n\t\t\t\t{\n\t\t\t\t\tUClass* cls = obj->PropertyData.Class;\n\t\t\t\t\tif (!cls || !obj->PropertyData.Data)\n\t\t\t\t\t\treturn nullptr;\n\t\t\t\t\tunsigned generation = Switch1EventGeneration();\n\t\t\t\t\tif (entry.cls != cls || entry.generation != generation)\n\t\t\t\t\t{\n\t\t\t\t\t\tentry.cls = cls;\n\t\t\t\t\t\tentry.generation = generation;\n\t\t\t\t\t\tentry.prop = nullptr;\n\t\t\t\t\t\tfor (UProperty* prop : cls->Properties)\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\tif (prop->Name == name)\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tentry.prop = prop;\n\t\t\t\t\t\t\t\tbreak;\n\t\t\t\t\t\t\t}\n\t\t\t\t\t\t}\n\t\t\t\t\t}\n\t\t\t\t\treturn entry.prop;\n\t\t\t\t};\n\t\t\t\tUProperty* captured = lookup(instance, capturedName, capturedCache);\n\t\t\t\tif (captured && captured->ValueType == ExpressionValueType::ValueObject && captured->ArrayDimension == 30 &&\n\t\t\t\t\tcaptured->DataOffset.DataOffset + 30 * sizeof(UObject*) <= instance->PropertyData.Size)\n\t\t\t\t{\n\t\t\t\t\tUObject** actors = static_cast<UObject**>(instance->GetProperty(captured));\n\t\t\t\t\tfor (int i = 0; i < 30; i++)\n\t\t\t\t\t{\n\t\t\t\t\t\tUObject* actor = actors[i];\n\t\t\t\t\t\tif (!actor)\n\t\t\t\t\t\t\tcontinue;\n\t\t\t\t\t\tsize_t slot = ((uintptr_t)actor->PropertyData.Class >> 4) & 63;\n\t\t\t\t\t\tUProperty* name = lookup(actor, cutName, cutCache[slot]);\n\t\t\t\t\t\tif (!name || name->ValueType != ExpressionValueType::ValueString || name->ArrayDimension != 1 ||\n\t\t\t\t\t\t\tname->DataOffset.DataOffset + sizeof(std::string) > actor->PropertyData.Size)\n\t\t\t\t\t\t\tbreak;\n\t\t\t\t\t\tif (StrTools::equals_ignore_case(*static_cast<std::string*>(actor->GetProperty(name)), subject))\n\t\t\t\t\t\t\treturn ExpressionValue::ObjectValue(actor);\n\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n#endif\n\t\t// While a singular function runs on an object, every singular call on that object is skipped:')

edit('Package/IniFile.h', '#include <map>', '#include <map>\n#if defined(FLIPENDO_SWITCH1)\n#include <memory>\n#include <unordered_map>\n#endif')

edit('Package/IniFile.h', '\tArray<IniKey> keys;\n\tbool hasNewKey', '\tArray<IniKey> keys;\n#if defined(FLIPENDO_SWITCH1)\n\tstd::shared_ptr<std::unordered_map<uint32_t, size_t>> switch1Index;\n#endif\n\tbool hasNewKey')

edit('Package/IniFile.cpp', 'static uint32_t HashIniString(const std::string& str)\n{\n', "static uint32_t HashIniString(const std::string& str)\n{\n#if defined(FLIPENDO_SWITCH1)\n\tchar buffer[128];\n\tif (str.size() <= sizeof(buffer))\n\t{\n\t\tfor (size_t i = 0; i < str.size(); i++)\n\t\t{\n\t\t\tunsigned char c = (unsigned char)str[i];\n\t\t\tbuffer[i] = (char)((c >= 'A' && c <= 'Z') ? c + ('a' - 'A') : (c < 128 ? c : tolower(c)));\n\t\t}\n\t\tuint32_t hash = 0;\n\t\tMurmurHash3_x86_32(buffer, (int)str.size(), 0, &hash);\n\t\treturn hash;\n\t}\n#endif\n")

edit('Package/IniFile.cpp', 'std::string IniSection::GetValue(const NameString& keyName, const std::string& defaultValue, const int index) const\n{\n\tuint32_t keyHash = HashIniString(keyName.ToString());\n', 'std::string IniSection::GetValue(const NameString& keyName, const std::string& defaultValue, const int index) const\n{\n\tuint32_t keyHash = HashIniString(keyName.ToString());\n#if defined(FLIPENDO_SWITCH1)\n\tif (switch1Index)\n\t{\n\t\tauto it = switch1Index->find(keyHash);\n\t\tif (it == switch1Index->end())\n\t\t\treturn defaultValue;\n\t\tstd::string value = keys[it->second].GetValue(index);\n\t\treturn value.empty() ? defaultValue : value;\n\t}\n#endif\n')

edit('Package/IniFile.cpp', 'bool IniSection::SetValue(const NameString& keyName, const std::string& newValue, const int index, const bool indexed)\n{\n\tint result = -1;\n\tuint32_t keyHash = HashIniString(keyName.ToString());\n\tfor (auto& key : keys)\n\t{\n', 'bool IniSection::SetValue(const NameString& keyName, const std::string& newValue, const int index, const bool indexed)\n{\n\tint result = -1;\n\tuint32_t keyHash = HashIniString(keyName.ToString());\n#if defined(FLIPENDO_SWITCH1)\n\tif (keys.size() >= 32 || switch1Index)\n\t{\n\t\tif (!switch1Index)\n\t\t{\n\t\t\tswitch1Index = std::make_shared<std::unordered_map<uint32_t, size_t>>();\n\t\t\tfor (size_t i = 0; i < keys.size(); i++)\n\t\t\t\tswitch1Index->emplace(keys[i].GetHash(), i);\n\t\t}\n\t\telse if (switch1Index.use_count() > 1)\n\t\t\tswitch1Index = std::make_shared<std::unordered_map<uint32_t, size_t>>(*switch1Index);\n\n\t\tauto it = switch1Index->find(keyHash);\n\t\tif (it != switch1Index->end())\n\t\t{\n\t\t\tIniKey& key = keys[it->second];\n\t\t\tresult = key.SetValue(newValue, index);\n\t\t\tresult |= key.SetIndexed(indexed);\n\t\t\treturn result == 1;\n\t\t}\n\t\tIniKey newKey(keyName.ToString(), keyHash);\n\t\tnewKey.SetValue(newValue, index);\n\t\tnewKey.SetIndexed(indexed);\n\t\tkeys.push_back(std::move(newKey));\n\t\tswitch1Index->emplace(keyHash, keys.size() - 1);\n\t\thasNewKey = true;\n\t\treturn true;\n\t}\n#endif\n\tfor (auto& key : keys)\n\t{\n')

edit('Package/IniFile.cpp', '\tif (result < 0)\n\t{\n\t\tIniKey newKey(keyName.ToString(), keyHash);\n\t\tnewKey.SetValues(newValues);\n\t\tnewKey.SetIndexed(indexed);\n\t\tkeys.push_back(std::move(newKey));\n\t\thasNewKey = true;\n\t\treturn true;\n\t}', '\tif (result < 0)\n\t{\n\t\tIniKey newKey(keyName.ToString(), keyHash);\n\t\tnewKey.SetValues(newValues);\n\t\tnewKey.SetIndexed(indexed);\n\t\tkeys.push_back(std::move(newKey));\n#if defined(FLIPENDO_SWITCH1)\n\t\tswitch1Index.reset();\n#endif\n\t\thasNewKey = true;\n\t\treturn true;\n\t}')

edit('Engine.cpp', '\t\t\t\t\tNameString packageName("Cutscenes\\\\" + file);\n\t\t\t\t\tfor (int thread = 0; thread < 20; thread++)\n\t\t\t\t\t{\n\t\t\t\t\t\tNameString section("Thread_" + std::to_string(thread));\n\t\t\t\t\t\tfor (int line = 0; line < 1000; line++)\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\tstd::string text = engine->packages->Localize(packageName, section, NameString("line_" + std::to_string(line)));', '\t\t\t\t\tstatic std::vector<NameString> switch1Sections, switch1Lines;\n\t\t\t\t\tif (switch1Sections.empty())\n\t\t\t\t\t\tfor (int i = 0; i < 20; i++)\n\t\t\t\t\t\t\tswitch1Sections.push_back(NameString("Thread_" + std::to_string(i)));\n\t\t\t\t\tNameString packageName("Cutscenes\\\\" + file);\n\t\t\t\t\tfor (int thread = 0; thread < 20; thread++)\n\t\t\t\t\t{\n\t\t\t\t\t\tconst NameString& section = switch1Sections[thread];\n\t\t\t\t\t\tfor (int line = 0; line < 1000; line++)\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\twhile ((int)switch1Lines.size() <= line)\n\t\t\t\t\t\t\t\tswitch1Lines.push_back(NameString("line_" + std::to_string(switch1Lines.size())));\n\t\t\t\t\t\t\tstd::string text = engine->packages->Localize(packageName, section, switch1Lines[line]);')

edit('Render/VisibleFrame.cpp', '\tUModel* model = engine->Level->Model;\n\tconst BspSurface& surface = model->Surfaces[node->Surf];\n\n\tint numverts = node->NumVertices;\n\tvec3* points = engine->render->GetTempVertexBuffer(numverts);', '\tUModel* model = engine->Level->Model;\n\tconst BspSurface& surface = model->Surfaces[node->Surf];\n\n#if defined(FLIPENDO_SWITCH1)\n\t// Avoid gathering vertices for one-sided surfaces facing away from the camera.\n\tif (!(dot(ViewLocation, vec4(node->PlaneX, node->PlaneY, node->PlaneZ, -node->PlaneW)) >= 0.0f))\n\t{\n\t\tuint32_t flags = surface.PolyFlags;\n\t\tif (surface.Material)\n\t\t\tflags |= surface.Material->PolyFlags();\n\t\tif (!(flags & PF_TwoSided))\n\t\t\treturn;\n\t}\n#endif\n\n\tint numverts = node->NumVertices;\n\tvec3* points = engine->render->GetTempVertexBuffer(numverts);')

edit('Render/BspClipper.cpp', '#include "Precomp.h"', '#include "Precomp.h"\n#if defined(FLIPENDO_SWITCH1) && defined(__GNUC__) && !defined(__clang__)\n#pragma GCC optimize ("O3")\n#endif')

edit('Render/VisibleFrame.cpp', '#include "Precomp.h"', '#include "Precomp.h"\n#if defined(FLIPENDO_SWITCH1) && defined(__GNUC__) && !defined(__clang__)\n#pragma GCC optimize ("O3")\n#endif')

edit('RenderDevice/Vulkan/VulkanRenderDevice.cpp', '#include "Precomp.h"', '#include "Precomp.h"\n#if defined(FLIPENDO_SWITCH1) && defined(__GNUC__) && !defined(__clang__)\n#pragma GCC optimize ("O3")\n#endif')

edit('VM/Frame.cpp', '#include "Precomp.h"', '#include "Precomp.h"\n#if defined(FLIPENDO_SWITCH1) && defined(__GNUC__) && !defined(__clang__)\n#pragma GCC optimize ("O3")\n#endif')

edit('Packages/Engine/Resources/USound.h', '\tvoid CheckSoundSamples();', '\tvoid CheckSoundSamples();\n#if defined(FLIPENDO_SWITCH1)\n\tvoid Switch1RegisterDecoded();\n#endif')

edit('Packages/Engine/Resources/USound.cpp', 'float USound::GetDuration()', '#if defined(FLIPENDO_SWITCH1)\nvoid USound::Switch1RegisterDecoded()\n{\n\tif (engine->audiodev)\n\t{\n\t\tif (AudioDevice* device = engine->audiodev->GetDevice())\n\t\t\tdevice->AddSound(this);\n\t}\n}\n#endif\n\nfloat USound::GetDuration()')

edit('VM/Frame.cpp', '\t\t// While a singular function runs on an object, every singular call on that object is skipped:', '#if defined(FLIPENDO_SWITCH1)\n\t\t// CutLog writes debugging messages to the hidden developer console.\n\t\tstatic const NameString cutLogName("CutLog");\n\t\tif (func->Name == cutLogName && func->StructParent && instance && engine->LaunchInfo.IsHarryPotter2() &&\n\t\t\tFrame::Traces.empty() && Frame::Breakpoints.empty())\n\t\t{\n\t\t\tstatic const NameString cutScript("CutScript");\n\t\t\tif (func->StructParent->Name == cutScript)\n\t\t\t{\n\t\t\t\tstruct Cache\n\t\t\t\t{\n\t\t\t\t\tUClass* cls = nullptr;\n\t\t\t\t\tunsigned generation = 0;\n\t\t\t\t\tUProperty* prop = nullptr;\n\t\t\t\t};\n\t\t\t\tstatic Cache cache[8];\n\t\t\t\tstatic UClass* version = nullptr;\n\t\t\t\tstatic unsigned versionGeneration = 0;\n\t\t\t\tunsigned generation = Switch1EventGeneration();\n\t\t\t\tif (!version || versionGeneration != generation)\n\t\t\t\t{\n\t\t\t\t\tstatic const NameString versionName("HGame.Version");\n\t\t\t\t\tversion = engine->packages->FindClass(versionName);\n\t\t\t\t\tversionGeneration = Switch1EventGeneration();\n\t\t\t\t\tgeneration = versionGeneration;\n\t\t\t\t}\n\t\t\t\tauto find = [&](UObject* obj, const char* text, int slot) -> UProperty*\n\t\t\t\t{\n\t\t\t\t\tif (!obj || !obj->PropertyData.Class || !obj->PropertyData.Data)\n\t\t\t\t\t\treturn nullptr;\n\t\t\t\t\tUClass* cls = obj->PropertyData.Class;\n\t\t\t\t\tCache& c = cache[slot];\n\t\t\t\t\tif (c.cls != cls || c.generation != generation)\n\t\t\t\t\t{\n\t\t\t\t\t\tc.cls = cls;\n\t\t\t\t\t\tc.generation = generation;\n\t\t\t\t\t\tc.prop = nullptr;\n\t\t\t\t\t\tconst NameString name(text);\n\t\t\t\t\t\tfor (UProperty* prop : cls->Properties)\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\tif (prop->Name == name)\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tc.prop = prop;\n\t\t\t\t\t\t\t\tbreak;\n\t\t\t\t\t\t\t}\n\t\t\t\t\t\t}\n\t\t\t\t\t}\n\t\t\t\t\treturn c.prop;\n\t\t\t\t};\n\t\t\t\tauto object = [&](UObject* obj, const char* text, int slot) -> UObject*\n\t\t\t\t{\n\t\t\t\t\tUProperty* p = find(obj, text, slot);\n\t\t\t\t\tif (!p || p->ValueType != ExpressionValueType::ValueObject || p->ArrayDimension != 1 ||\n\t\t\t\t\t\tp->DataOffset.DataOffset + sizeof(UObject*) > obj->PropertyData.Size)\n\t\t\t\t\t\treturn nullptr;\n\t\t\t\t\treturn *static_cast<UObject**>(obj->GetProperty(p));\n\t\t\t\t};\n\t\t\t\t// -1: missing, 0: false, 1: true\n\t\t\t\tauto boolean = [&](UObject* obj, const char* text, int slot) -> int\n\t\t\t\t{\n\t\t\t\t\tUProperty* p = find(obj, text, slot);\n\t\t\t\t\tif (!p || p->ValueType != ExpressionValueType::ValueBool || p->ArrayDimension != 1 ||\n\t\t\t\t\t\tp->DataOffset.DataOffset + sizeof(uint32_t) > obj->PropertyData.Size)\n\t\t\t\t\t\treturn -1;\n\t\t\t\t\treturn (bool)obj->BoolValue(p->DataOffset) ? 1 : 0;\n\t\t\t\t};\n\t\t\t\tif (version && boolean(version, "bDebugEnabled", 0) == 0)\n\t\t\t\t{\n\t\t\t\t\tUActor* actor = UObject::TryCast<UActor>(instance);\n\t\t\t\t\tUObject* level = actor ? static_cast<UObject*>(actor->Level()) : nullptr;\n\t\t\t\t\tUObject* harry = object(level, "PlayerHarryActor", 1);\n\t\t\t\t\tUObject* player = object(harry, "Player", 2);\n\t\t\t\t\tUObject* console = object(player, "Console", 3);\n\t\t\t\t\tif (console && boolean(console, "bShowConsole", 4) == 0 &&\n\t\t\t\t\t\tboolean(console, "bShowCutConsole", 5) == 0)\n\t\t\t\t\t\treturn ExpressionValue::NothingValue();\n\t\t\t\t}\n\t\t\t}\n\t\t}\n#endif\n\t\t// While a singular function runs on an object, every singular call on that object is skipped:')

edit('VM/Frame.cpp', '#include "Precomp.h"', '#include "Precomp.h"\n#if defined(FLIPENDO_SWITCH1)\n#include "Packages/Engine/Actors/Info/ULevelInfo.h"\n#endif')

edit('Package/IniFile.cpp', '\tsize_t pos = 0;\n\tstd::string line;\n\tstd::string sectionName;\n\twhile (ReadLine(text, pos, line))\n\t{', '\tsize_t pos = 0;\n\tstd::string line;\n\tstd::string sectionName;\n#if defined(FLIPENDO_SWITCH1)\n\tsize_t switch1Section = (size_t)-1;\n#endif\n\twhile (ReadLine(text, pos, line))\n\t{')

edit('Package/IniFile.cpp', '\t\t\tsectionName = line.substr(1, line.size() - 2);\n\t\t}', '\t\t\tsectionName = line.substr(1, line.size() - 2);\n#if defined(FLIPENDO_SWITCH1)\n\t\t\tswitch1Section = (size_t)-1;\n#endif\n\t\t}')

edit('Package/IniFile.cpp', '\t\t\t\t\tIniSection& section = AddUniqueSection(sectionName);\n\t\t\t\t\tsection.SetValue(name, value, index, indexed);', '#if defined(FLIPENDO_SWITCH1)\n\t\t\t\t\tif (switch1Section == (size_t)-1)\n\t\t\t\t\t{\n\t\t\t\t\t\tIniSection& found = AddUniqueSection(sectionName);\n\t\t\t\t\t\tswitch1Section = (size_t)(&found - sections.data());\n\t\t\t\t\t}\n\t\t\t\t\tIniSection& section = sections[switch1Section];\n#else\n\t\t\t\t\tIniSection& section = AddUniqueSection(sectionName);\n#endif\n\t\t\t\t\tsection.SetValue(name, value, index, indexed);')

edit('Render/BspClipper.cpp', '\tnumSurfs++;\n\n\tShadedVertex buffer[3];', '\tnumSurfs++;\n\n#if defined(FLIPENDO_SWITCH1)\n\t// Test a whole polygon once before splitting it into triangles.\n\tif (count > 3 && count <= 32)\n\t{\n\t\tShadedVertex transformed[32];\n\t\tunsigned outside = 63;\n\t\tunsigned anyOutside = 0;\n\t\tfor (uint32_t i = 0; i < count; i++)\n\t\t{\n\t\t\tvec4 p = WorldToProjection * vec4(vertices[i], 1.0f);\n\t\t\tfloat d = dot(PortalPlane, vec4(vertices[i], 1.0f));\n\t\t\ttransformed[i].position = p;\n\t\t\ttransformed[i].clipDistance = d;\n\t\t\tunsigned code = 0;\n\t\t\tcode |= (p.x + p.w < 0.0f) ? 1 : 0;\n\t\t\tcode |= (p.w - p.x < 0.0f) ? 2 : 0;\n\t\t\tcode |= (p.y + p.w < 0.0f) ? 4 : 0;\n\t\t\tcode |= (p.w - p.y < 0.0f) ? 8 : 0;\n\t\t\tcode |= (p.z + p.w < 0.0f) ? 16 : 0;\n\t\t\tcode |= (d < 0.0f) ? 32 : 0;\n\t\t\toutside &= code;\n\t\t\tanyOutside |= code;\n\t\t}\n\t\tif (outside)\n\t\t\treturn false;\n\n\t\tif (!anyOutside)\n\t\t{\n\t\t\tfloat minx = 1e30f, maxx = -1e30f, miny = 1e30f, maxy = -1e30f;\n\t\t\tbool valid = true;\n\t\t\tfor (uint32_t i = 0; i < count; i++)\n\t\t\t{\n\t\t\t\tconst vec4& p = transformed[i].position;\n\t\t\t\tif (!(p.w > 0.0f))\n\t\t\t\t{\n\t\t\t\t\tvalid = false;\n\t\t\t\t\tbreak;\n\t\t\t\t}\n\t\t\t\tfloat inv = 1.0f / p.w;\n\t\t\t\tfloat x = (float)ViewportWidth * (1.0f + p.x * inv) * 0.5f;\n\t\t\t\tfloat y = (float)ViewportHeight * (1.0f - p.y * inv) * 0.5f;\n\t\t\t\tminx = std::min(minx, x); maxx = std::max(maxx, x);\n\t\t\t\tminy = std::min(miny, y); maxy = std::max(maxy, y);\n\t\t\t}\n\t\t\tif (valid)\n\t\t\t{\n\t\t\t\tint x0 = std::max((int)std::floor(minx) - 2, 0);\n\t\t\t\tint x1 = std::min((int)std::ceil(maxx) + 2, (int)ViewportWidth);\n\t\t\t\tint y0 = std::max((int)std::floor(miny) - 2, 0);\n\t\t\t\tint y1 = std::min((int)std::ceil(maxy) + 2, (int)ViewportHeight);\n\t\t\t\tif (x0 >= x1 || y0 >= y1)\n\t\t\t\t\treturn false;\n\t\t\t\tif (y1 - y0 <= 24)\n\t\t\t\t{\n\t\t\t\t\tbool visible = false;\n\t\t\t\t\tfor (int y = y0; y < y1; y++)\n\t\t\t\t\t{\n\t\t\t\t\t\tif (IsVisible((int16_t)y, (int16_t)x0, (int16_t)x1))\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\tvisible = true;\n\t\t\t\t\t\t\tbreak;\n\t\t\t\t\t\t}\n\t\t\t\t\t}\n\t\t\t\t\tif (!visible)\n\t\t\t\t\t\treturn false;\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\n\t\tbool result = false;\n\t\tconst ShadedVertex* tri[3] = { &transformed[0], &transformed[1], &transformed[2] };\n\t\tfor (uint32_t i = 2; i < count; i++)\n\t\t{\n\t\t\ttri[1] = &transformed[i - 1];\n\t\t\ttri[2] = &transformed[i];\n\t\t\tresult |= DrawTriangle(tri, solid, false);\n\t\t}\n\t\treturn result;\n\t}\n#endif\n\n\tShadedVertex buffer[3];')

edit('Packages/Engine/Resources/Level/ULevel.cpp', "\t// Returns false when this actor's update is postponed.\n", "\t// The camera takes its place and direction from the actors that tick before it (its fly-to controller, its\n\t// target, the target's own controller). A cutscene often leaves these hidden and far from the view.\n\tbool Switch1DrivesCamera(const UActor* actor, UActor* current, int depth = 0)\n\t{\n\t\tif (!current || depth > 5)\n\t\t\treturn false;\n\t\tif (current == actor)\n\t\t\treturn true;\n\t\tif (!engine->LaunchInfo.IsHarryPotter2())\n\t\t\treturn Switch1DrivesCamera(actor, current->Owner(), depth + 1);\n\t\tfor (int i = 0; i < 3; i++)\n\t\t{\n\t\t\tif (Switch1DrivesCamera(actor, HP2::TickBefore(current, i), depth + 1))\n\t\t\t\treturn true;\n\t\t}\n\t\treturn false;\n\t}\n\n\t// A hidden controller moves its owner, so the owner's place and visibility decide its rate.\n\tUActor* Switch1RateActor(UActor* actor)\n\t{\n\t\tUActor* owner = actor->Owner();\n\t\tif (owner && engine->LaunchInfo.IsHarryPotter2() &&\n\t\t\t(HP2::TickBefore(owner, 0) == actor || HP2::TickBefore(owner, 1) == actor))\n\t\t\treturn owner;\n\t\treturn actor;\n\t}\n\n\t// Returns false when this actor's update is postponed.\n")

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\t\tvec3 d = actor->Location() - player->Location();\n\t\t\tvec3 c = actor->Location() - engine->CameraLocation;\n\t\t\tfloat dist2 = std::min(dot(d, d), dot(c, c));\n\t\t\tbool visible = engine->render->FrameCounter - actor->Switch1VisibleFrame <= 8;\n\t\t\tif (kind == 2)', '\t\t\tUActor* rateActor = kind == 3 ? Switch1RateActor(actor) : actor;\n\t\t\tvec3 d = rateActor->Location() - player->Location();\n\t\t\tvec3 c = rateActor->Location() - engine->CameraLocation;\n\t\t\tfloat dist2 = std::min(dot(d, d), dot(c, c));\n\t\t\tbool visible = engine->render->FrameCounter - rateActor->Switch1VisibleFrame <= 8;\n\t\t\tif (kind == 2)')

edit('Packages/Engine/Resources/Level/ULevel.cpp', '\t\tif (interval <= 0.0f || elapsed <= 0.0f)\n', '\t\tif (interval > 0.0f && (kind == 3 || kind == 5) && Switch1DrivesCamera(actor, engine->CameraActor))\n\t\t\tinterval = 0.0f;\n\t\tif (interval <= 0.0f || elapsed <= 0.0f)\n')

# End both worker threads at exit. A thread still alive then keeps the heap pages of its stack blocked, and hbmenu
# starts the next homebrew in the same process with the same heap.
edit('Packages/Engine/Resources/USound.cpp', ' std::vector<Switch1PendingSound> pending; // main thread only\n', ' std::vector<Switch1PendingSound> pending; // main thread only\n bool stop = false;\n')

edit('Packages/Engine/Resources/USound.cpp',
"""      d->changed.wait(lock, [d]() { return !d->queue.empty(); });
""",
"""      d->changed.wait(lock, [d]() { return d->stop || !d->queue.empty(); });
      if (d->stop)
       return;
""")

edit('Packages/Engine/Resources/USound.cpp', 'static void Switch1FinishSoundDecode(USound* sound)\n{',
"""void Switch1StopSoundDecode()
{
 if (!switch1Decoder)
  return;
 Switch1CancelSoundDecode();
 {
  std::lock_guard<std::mutex> lock(switch1Decoder->mutex);
  switch1Decoder->stop = true;
 }
 switch1Decoder->changed.notify_all();
 switch1Decoder->thread.join();
 delete switch1Decoder;
 switch1Decoder = nullptr;
}

static void Switch1FinishSoundDecode(USound* sound)
{""")

edit('GameApp.cpp', '#include "switch1_applet_gate.h"\n#endif\n',
"""#include "switch1_applet_gate.h"
#include "HP2.h"

void Switch1StopSoundDecode();

static void Switch1StopWorkers()
{
	Switch1StopSoundDecode();
	HP2::StopMusicLoader();
}
#endif
""")

edit('GameApp.cpp', '\t\t\tDeinitWidgetResources();\n\t\t\treturn 1;\n', '\t\t\tDeinitWidgetResources();\n#if defined(FLIPENDO_SWITCH1)\n\t\t\tSwitch1StopWorkers();\n#endif\n\t\t\treturn 1;\n')

edit('GameApp.cpp', '\tDeinitWidgetResources();\n\tSwitchStartupWatchdogStop();\n', '\tDeinitWidgetResources();\n#if defined(FLIPENDO_SWITCH1)\n\tSwitch1StopWorkers();\n#endif\n\tSwitchStartupWatchdogStop();\n')

for name, text in files.items():
    p = engine / name
    if p.read_text() != text:
        p.write_text(text)
print("performance overlay applied")
