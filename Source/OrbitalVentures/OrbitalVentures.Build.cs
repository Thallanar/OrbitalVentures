using UnrealBuildTool;

public class OrbitalVentures : ModuleRules
{
	public OrbitalVentures(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "OrbitalCore", "VehicleSim", "GameUI", "Slate", "SlateCore", "CesiumRuntime", "RenderCore", "RHI", "BaseBuilding", "ProceduralMeshComponent", "ImageCore" });
	}
}
