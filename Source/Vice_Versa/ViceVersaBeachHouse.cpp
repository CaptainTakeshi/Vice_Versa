#include "ViceVersaBeachHouse.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

AViceVersaBeachHouse::AViceVersaBeachHouse()
{
	PrimaryActorTick.bCanEverTick = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* Cube = CubeFinder.Object;

	// Extra paper colours made by viceversa_step1.py. The room parts below use
	// these directly, so ApplyMaterials() leaves them alone (they use Kind None).
	const TCHAR* FloorMat = TEXT("/Game/ViceVersa/Materials/MI_VV_Floor");
	const TCHAR* MetalMat = TEXT("/Game/ViceVersa/Materials/MI_VV_Metal");
	const TCHAR* FabricMat = TEXT("/Game/ViceVersa/Materials/MI_VV_Fabric");
	const TCHAR* CouchMat = TEXT("/Game/ViceVersa/Materials/MI_VV_Couch");
	const TCHAR* BambooMat = TEXT("/Game/ViceVersa/Materials/MI_VV_Bamboo");
	const TCHAR* LineMat = TEXT("/Game/ViceVersa/Materials/MI_VV_Line");

	auto Tint = [](UStaticMeshComponent* Made, const TCHAR* Path)
	{
		if (Made == nullptr)
		{
			return;
		}
		UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, Path);
		if (Material == nullptr)
		{
			Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/ViceVersa/Materials/MI_VV_Trim"));
		}
		if (Material != nullptr)
		{
			Made->SetMaterial(0, Material);
		}
	};

	// Un-outlined part with its own colour. No outline by design: an outline on
	// every cushion turns the room into noise.
	auto Furn = [this, Cube, &Tint](const TCHAR* Name, const FVector& Location, const FRotator& Rotation,
		const FVector& Scale, bool bCollision, const TCHAR* Path) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* Made = MakePart(Name, Cube, Location, Rotation, Scale, bCollision, EHousePart::None);
		Tint(Made, Path);
		return Made;
	};

	// Flat paper: no outline hull per part. The last argument stays on every
	// call so the building list reads exactly as before; it is ignored now.
	auto Part = [this, Cube](const TCHAR* Name, const FVector& Location, const FRotator& Rotation,
		const FVector& Scale, bool bCollision, EHousePart Kind, float /*OutlineScale*/) -> UStaticMeshComponent*
	{
		return MakePart(Name, Cube, Location, Rotation, Scale, bCollision, Kind);
	};

	const FRotator Flat = FRotator::ZeroRotator;
	const FRotator Yaw90(0.0f, 90.0f, 0.0f);

	// =====================================================================
	// SHELL - 8.6 m wide by 8.5 m deep, front faces -Y.
	// =====================================================================

	// Fifteen timber stilts hold the deck off the sand.
	for (int32 Column = 0; Column < 5; ++Column)
	{
		const float X = -370.0f + Column * 185.0f;
		for (int32 Row = 0; Row < 3; ++Row)
		{
			const float Y = -260.0f + Row * 370.0f;
			Part(*FString::Printf(TEXT("Stilt%d%d"), Column, Row),
				FVector(X, Y, 131.0f), Flat, FVector(0.2f, 0.2f, 2.62f), true, EHousePart::Wood, 1.06f);
		}
	}

	// Deck is the porch and the interior floor: top face at 274 cm.
	Part(TEXT("Deck"), FVector(0.0f, 45.0f, 262.0f), Flat, FVector(9.4f, 10.1f, 0.24f), true,
		EHousePart::Wood, 1.008f);

	// Hollow teal walls. The front leaves a 120 by 200 cm doorway at x -170..-50.
	Part(TEXT("WallBack"), FVector(0.0f, 520.0f, 399.0f), Flat, FVector(8.6f, 0.2f, 2.5f), true,
		EHousePart::House, 1.008f);
	Part(TEXT("WallLeft"), FVector(-420.0f, 105.0f, 399.0f), Flat, FVector(0.2f, 8.1f, 2.5f), true,
		EHousePart::House, 1.008f);
	Part(TEXT("WallRight"), FVector(420.0f, 105.0f, 399.0f), Flat, FVector(0.2f, 8.1f, 2.5f), true,
		EHousePart::House, 1.008f);
	Part(TEXT("WallFrontLeft"), FVector(-300.0f, -310.0f, 399.0f), Flat, FVector(2.6f, 0.2f, 2.5f), true,
		EHousePart::House, 1.008f);
	Part(TEXT("WallFrontRight"), FVector(190.0f, -310.0f, 399.0f), Flat, FVector(4.8f, 0.2f, 2.5f), true,
		EHousePart::House, 1.008f);
	Part(TEXT("DoorHeader"), FVector(-110.0f, -310.0f, 499.0f), Flat, FVector(1.2f, 0.2f, 0.5f), true,
		EHousePart::House, 1.02f);

	// Band under the eave closes the gap between the wall top and the roof.
	Part(TEXT("EaveBandFront"), FVector(0.0f, -310.0f, 535.0f), Flat, FVector(8.6f, 0.24f, 0.22f), false,
		EHousePart::House, 1.0f);
	Part(TEXT("EaveBandBack"), FVector(0.0f, 520.0f, 535.0f), Flat, FVector(8.6f, 0.24f, 0.22f), false,
		EHousePart::House, 1.0f);
	Part(TEXT("EaveBandLeft"), FVector(-420.0f, 105.0f, 535.0f), Flat, FVector(0.24f, 8.1f, 0.22f), false,
		EHousePart::House, 1.0f);
	Part(TEXT("EaveBandRight"), FVector(420.0f, 105.0f, 535.0f), Flat, FVector(0.24f, 8.1f, 0.22f), false,
		EHousePart::House, 1.0f);

	// Corner boards and the door casing.
	Part(TEXT("TrimCornerFL"), FVector(-432.0f, -322.0f, 399.0f), Flat, FVector(0.26f, 0.26f, 2.5f), false,
		EHousePart::Trim, 1.05f);
	Part(TEXT("TrimCornerFR"), FVector(432.0f, -322.0f, 399.0f), Flat, FVector(0.26f, 0.26f, 2.5f), false,
		EHousePart::Trim, 1.05f);
	Part(TEXT("TrimCornerBL"), FVector(-432.0f, 532.0f, 399.0f), Flat, FVector(0.26f, 0.26f, 2.5f), false,
		EHousePart::Trim, 1.05f);
	Part(TEXT("TrimCornerBR"), FVector(432.0f, 532.0f, 399.0f), Flat, FVector(0.26f, 0.26f, 2.5f), false,
		EHousePart::Trim, 1.05f);
	Part(TEXT("DoorCasingL"), FVector(-176.0f, -322.0f, 376.0f), Flat, FVector(0.1f, 0.04f, 2.04f), false,
		EHousePart::Trim, 1.06f);
	Part(TEXT("DoorCasingR"), FVector(-44.0f, -322.0f, 376.0f), Flat, FVector(0.1f, 0.04f, 2.04f), false,
		EHousePart::Trim, 1.06f);
	Part(TEXT("DoorCasingTop"), FVector(-110.0f, -322.0f, 481.0f), Flat, FVector(1.44f, 0.04f, 0.12f), false,
		EHousePart::Trim, 1.06f);

	// A door leaf keeps its shut pose in a component tag. The player character
	// reads it and pushes the leaf open when the player walks into it, so no door
	// state is stored anywhere and a saved level always reads shut.
	// Tag: DoorHome = x,y,z of the shut pose, its yaw, the swing in degrees, and
	// +1 or -1 for the end of the leaf that holds the hinge.
	auto Door = [](UStaticMeshComponent* Panel, const FVector& Home, float Yaw, float Swing, float HingeEnd)
	{
		if (Panel == nullptr)
		{
			return;
		}
		// A shut leaf is solid, so the player has to push it to get through.
		Panel->SetCollisionProfileName(TEXT("BlockAllDynamic"));
		Panel->ComponentTags.Add(FName(*FString::Printf(TEXT("DoorHome=%.1f,%.1f,%.1f,%.1f,%.1f,%.1f"),
			Home.X, Home.Y, Home.Z, Yaw, Swing, HingeEnd)));
	};

	// The front door sits shut in its frame: 6 cm thick, 110 wide, inside the
	// 120 cm opening at x -170..-50, hung on the left jamb at x -165.
	UStaticMeshComponent* FrontDoor = Part(TEXT("DoorPanel"), FVector(-110.0f, -310.0f, 373.0f), Yaw90,
		FVector(0.06f, 1.1f, 1.96f), false, EHousePart::Wood, 1.04f);
	Door(FrontDoor, FVector(-110.0f, -310.0f, 373.0f), 90.0f, 95.0f, 1.0f);

	// Windows, outside: white frame with the sky-blue glass panel proud of it.
	for (int32 Index = 0; Index < 3; ++Index)
	{
		const float X = Index == 0 ? -245.0f : (Index == 1 ? 80.0f : 250.0f);
		Part(*FString::Printf(TEXT("WindowFrameOut%d"), Index), FVector(X, -321.0f, 420.0f), Flat,
			FVector(1.3f, 0.04f, 1.1f), false, EHousePart::Trim, 1.04f);
		Part(*FString::Printf(TEXT("WindowGlassOut%d"), Index), FVector(X, -325.0f, 420.0f), Flat,
			FVector(0.98f, 0.02f, 0.82f), false, EHousePart::Glass, 1.0f);
	}
	Part(TEXT("SideWindowFrameOut"), FVector(-431.0f, -60.0f, 420.0f), Yaw90,
		FVector(1.1f, 0.04f, 1.3f), false, EHousePart::Trim, 1.04f);
	Part(TEXT("SideWindowGlassOut"), FVector(-435.0f, -60.0f, 420.0f), Yaw90,
		FVector(0.9f, 0.02f, 1.1f), false, EHousePart::Glass, 1.0f);
	Part(TEXT("BackWindowFrameOut"), FVector(250.0f, 531.0f, 430.0f), Flat,
		FVector(1.3f, 0.04f, 1.1f), false, EHousePart::Trim, 1.04f);
	Part(TEXT("BackWindowGlassOut"), FVector(250.0f, 534.0f, 430.0f), Flat,
		FVector(0.98f, 0.02f, 0.82f), false, EHousePart::Glass, 1.0f);

	// Vertical plank lines, flat, 1.5 cm proud of each wall, darker siding colour.
	for (int32 Index = 0; Index < 20; ++Index)
	{
		const float X = -430.0f + Index * 45.0f;
		if (X > -176.0f && X < -44.0f)
		{
			continue;
		}
		Part(*FString::Printf(TEXT("SidingFront%d"), Index), FVector(X, -321.5f, 399.0f), Flat,
			FVector(0.04f, 0.02f, 2.5f), false, EHousePart::Siding, 1.0f);
		if ((X > -158.0f && X < -62.0f) || (X > 185.0f && X < 315.0f))
		{
			continue;
		}
		Part(*FString::Printf(TEXT("SidingBack%d"), Index), FVector(X, 531.5f, 399.0f), Flat,
			FVector(0.04f, 0.02f, 2.5f), false, EHousePart::Siding, 1.0f);
	}
	for (int32 Index = 0; Index < 19; ++Index)
	{
		const float Y = -300.0f + Index * 45.0f;
		Part(*FString::Printf(TEXT("SidingLeft%d"), Index), FVector(-431.5f, Y, 399.0f), Flat,
			FVector(0.02f, 0.04f, 2.5f), false, EHousePart::Siding, 1.0f);
		Part(*FString::Printf(TEXT("SidingRight%d"), Index), FVector(431.5f, Y, 399.0f), Flat,
			FVector(0.02f, 0.04f, 2.5f), false, EHousePart::Siding, 1.0f);
	}

	// Porch: three white posts hold the roof edge clear of the stair landing.
	for (int32 Index = 0; Index < 3; ++Index)
	{
		const float X = Index == 0 ? -470.0f : (Index == 1 ? 0.0f : 470.0f);
		Part(*FString::Printf(TEXT("PorchPost%d"), Index), FVector(X, -440.0f, 404.0f), Flat,
			FVector(0.2f, 0.2f, 2.6f), true, EHousePart::Trim, 1.06f);
	}
	Part(TEXT("PorchBeam"), FVector(0.0f, -444.0f, 528.0f), Flat, FVector(9.6f, 0.24f, 0.18f), false,
		EHousePart::Trim, 1.04f);

	// Wood rail leaves the two metre gap at the steps and runs down both sides.
	Part(TEXT("RailFrontL"), FVector(-340.0f, -452.0f, 330.0f), Flat, FVector(2.6f, 0.08f, 0.08f), false,
		EHousePart::Wood, 1.08f);
	Part(TEXT("RailFrontR"), FVector(230.0f, -452.0f, 330.0f), Flat, FVector(4.8f, 0.08f, 0.08f), false,
		EHousePart::Wood, 1.08f);
	Part(TEXT("RailLeft"), FVector(-462.0f, 40.0f, 330.0f), Flat, FVector(0.08f, 9.8f, 0.08f), false,
		EHousePart::Wood, 1.08f);
	Part(TEXT("RailRight"), FVector(462.0f, 40.0f, 330.0f), Flat, FVector(0.08f, 9.8f, 0.08f), false,
		EHousePart::Wood, 1.08f);
	for (int32 Index = 0; Index < 16; ++Index)
	{
		const float X = -450.0f + Index * 60.0f;
		if (X > -210.0f && X < -10.0f)
		{
			continue;
		}
		Part(*FString::Printf(TEXT("BalusterFront%d"), Index),
			FVector(X, -452.0f, 302.0f), Flat, FVector(0.05f, 0.05f, 0.56f), false,
			EHousePart::Wood, 1.1f);
	}
	for (int32 Index = 0; Index < 12; ++Index)
	{
		const float Y = -420.0f + Index * 80.0f;
		Part(*FString::Printf(TEXT("BalusterLeft%d"), Index),
			FVector(-462.0f, Y, 302.0f), Flat, FVector(0.05f, 0.05f, 0.56f), false,
			EHousePart::Wood, 1.1f);
		Part(*FString::Printf(TEXT("BalusterRight%d"), Index),
			FVector(462.0f, Y, 302.0f), Flat, FVector(0.05f, 0.05f, 0.56f), false,
			EHousePart::Wood, 1.1f);
	}

	// Ten timber steps from the sand to the deck at x -110, in front of the door.
	for (int32 Index = 0; Index < 10; ++Index)
	{
		Part(*FString::Printf(TEXT("Step%d"), Index),
			FVector(-110.0f, -474.0f - Index * 28.0f, 232.9f - Index * 27.4f), Flat,
			FVector(1.8f, 0.28f, 0.274f), true, EHousePart::Wood, 1.02f);
	}

	// Gable roof with the ridge running front to back. Same 14.5 degree pitch as
	// before; the ridge is at 655 cm and the panels reach x +-490.
	Part(TEXT("RoofRight"), FVector(245.0f, 40.0f, 591.5f), FRotator(-14.5f, 0.0f, 0.0f),
		FVector(5.06f, 10.6f, 0.12f), true, EHousePart::Roof, 1.01f);
	Part(TEXT("RoofLeft"), FVector(-245.0f, 40.0f, 591.5f), FRotator(14.5f, 0.0f, 0.0f),
		FVector(5.06f, 10.6f, 0.12f), true, EHousePart::Roof, 1.01f);
	Part(TEXT("RidgeCap"), FVector(0.0f, 40.0f, 655.0f), Flat, FVector(0.22f, 10.7f, 0.16f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("EaveFasciaL"), FVector(-490.0f, 40.0f, 527.0f), Flat, FVector(0.14f, 10.6f, 0.26f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("EaveFasciaR"), FVector(490.0f, 40.0f, 527.0f), Flat, FVector(0.14f, 10.6f, 0.26f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("RakeFL"), FVector(-245.0f, -490.0f, 591.5f), FRotator(14.5f, 0.0f, 0.0f),
		FVector(5.06f, 0.14f, 0.26f), false, EHousePart::Trim, 1.0f);
	Part(TEXT("RakeFR"), FVector(245.0f, -490.0f, 591.5f), FRotator(-14.5f, 0.0f, 0.0f),
		FVector(5.06f, 0.14f, 0.26f), false, EHousePart::Trim, 1.0f);
	Part(TEXT("RakeBL"), FVector(-245.0f, 570.0f, 591.5f), FRotator(14.5f, 0.0f, 0.0f),
		FVector(5.06f, 0.14f, 0.26f), false, EHousePart::Trim, 1.0f);
	Part(TEXT("RakeBR"), FVector(245.0f, 570.0f, 591.5f), FRotator(-14.5f, 0.0f, 0.0f),
		FVector(5.06f, 0.14f, 0.26f), false, EHousePart::Trim, 1.0f);
	for (int32 Index = 0; Index < 8; ++Index)
	{
		const float StepWidth = 8.6f * (1.0f - (Index + 0.5f) / 8.0f);
		const float StepZ = 532.2f + Index * 16.4f;
		Part(*FString::Printf(TEXT("GableFront%d"), Index), FVector(0.0f, -321.5f, StepZ), Flat,
			FVector(StepWidth, 0.03f, 0.164f), false, EHousePart::House, 1.02f);
		Part(*FString::Printf(TEXT("GableBack%d"), Index), FVector(0.0f, 531.5f, StepZ), Flat,
			FVector(StepWidth, 0.03f, 0.164f), false, EHousePart::House, 1.02f);
	}

	// One hard offset shadow slab under the whole house.
	ShadowSlab = MakePart(TEXT("HouseShadow"), Cube, FVector(0.0f, 20.0f, 0.7f),
		Flat, FVector(11.0f, 11.8f, 0.012f), false, EHousePart::None);
	if (ShadowSlab)
	{
		ShadowSlab->SetCastShadow(false);
		// UpdateShadows reads this run; without the tag a slab grows on every
		// refresh, because it feeds its own written scale back in.
		ShadowSlab->ComponentTags.Add(FName(TEXT("ShadowRun=1100")));
	}

	// =====================================================================
	// INTERIOR SHELL - cream floor, wall liners, sloped ceiling.
	// =====================================================================

	Furn(TEXT("InteriorFloor"), FVector(0.0f, 105.0f, 275.5f), Flat, FVector(8.2f, 8.1f, 0.03f),
		false, FloorMat);

	// Cream boards cover the inside faces of the teal walls, with a door gap at
	// the front. These are what the room reads as, not the siding.
	Part(TEXT("LinerFrontL"), FVector(-293.0f, -298.5f, 399.0f), Flat, FVector(2.34f, 0.03f, 2.5f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("LinerFrontR"), FVector(183.0f, -298.5f, 399.0f), Flat, FVector(4.54f, 0.03f, 2.5f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("LinerFrontHead"), FVector(-110.0f, -298.5f, 499.0f), Flat, FVector(1.2f, 0.03f, 0.5f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("LinerLeft"), FVector(-408.5f, 105.0f, 399.0f), Flat, FVector(0.03f, 8.1f, 2.5f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("LinerRight"), FVector(408.5f, 105.0f, 399.0f), Flat, FVector(0.03f, 8.1f, 2.5f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("LinerBack"), FVector(0.0f, 508.5f, 399.0f), Flat, FVector(8.2f, 0.03f, 2.5f), false,
		EHousePart::Trim, 1.0f);

	// Stepped cream boards close the wall up to the sloped ceiling at both gables.
	for (int32 Index = 0; Index < 8; ++Index)
	{
		const float StepWidth = 8.2f * (1.0f - (Index + 0.5f) / 8.0f);
		const float StepZ = 530.625f + Index * 13.25f;
		Part(*FString::Printf(TEXT("GableInFront%d"), Index), FVector(0.0f, -298.5f, StepZ), Flat,
			FVector(StepWidth, 0.03f, 0.1325f), false, EHousePart::Trim, 1.0f);
		Part(*FString::Printf(TEXT("GableInBack%d"), Index), FVector(0.0f, 508.5f, StepZ), Flat,
			FVector(StepWidth, 0.03f, 0.1325f), false, EHousePart::Trim, 1.0f);
	}

	// Plank grooves on the visible cream walls.
	for (int32 Index = 0; Index < 7; ++Index)
	{
		Furn(*FString::Printf(TEXT("GrooveFrontL%d"), Index),
			FVector(-404.0f + Index * 37.0f, -296.8f, 399.0f), Flat,
			FVector(0.02f, 0.02f, 2.5f), false, LineMat);
	}
	for (int32 Index = 0; Index < 12; ++Index)
	{
		Furn(*FString::Printf(TEXT("GrooveFrontR%d"), Index),
			FVector(-38.0f + Index * 40.0f, -296.8f, 399.0f), Flat,
			FVector(0.02f, 0.02f, 2.5f), false, LineMat);
	}
	for (int32 Index = 0; Index < 14; ++Index)
	{
		const float Y = -294.0f + Index * 60.0f;
		Furn(*FString::Printf(TEXT("GrooveLeft%d"), Index),
			FVector(-406.8f, Y, 399.0f), Flat, FVector(0.02f, 0.02f, 2.5f), false, LineMat);
		Furn(*FString::Printf(TEXT("GrooveRight%d"), Index),
			FVector(406.8f, Y, 399.0f), Flat, FVector(0.02f, 0.02f, 2.5f), false, LineMat);
	}
	for (int32 Index = 0; Index < 12; ++Index)
	{
		Furn(*FString::Printf(TEXT("GrooveBack%d"), Index),
			FVector(-330.0f + Index * 60.0f, 506.8f, 399.0f), Flat,
			FVector(0.02f, 0.02f, 2.5f), false, LineMat);
	}

	// Baseboards.
	Furn(TEXT("BaseFrontL"), FVector(-293.0f, -297.0f, 281.0f), Flat, FVector(2.34f, 0.03f, 0.1f),
		false, LineMat);
	Furn(TEXT("BaseFrontR"), FVector(183.0f, -297.0f, 281.0f), Flat, FVector(4.54f, 0.03f, 0.1f),
		false, LineMat);
	Furn(TEXT("BaseLeft"), FVector(-407.0f, 105.0f, 281.0f), Flat, FVector(0.03f, 8.1f, 0.1f),
		false, LineMat);
	Furn(TEXT("BaseRight"), FVector(407.0f, 105.0f, 281.0f), Flat, FVector(0.03f, 8.1f, 0.1f),
		false, LineMat);
	Furn(TEXT("BaseBack"), FVector(0.0f, 507.0f, 281.0f), Flat, FVector(8.2f, 0.03f, 0.1f),
		false, LineMat);

	// Interior window panels, so the room sees sky and not a cream board.
	for (int32 Index = 0; Index < 3; ++Index)
	{
		const float X = Index == 0 ? -245.0f : (Index == 1 ? 80.0f : 250.0f);
		Part(*FString::Printf(TEXT("WindowFrameIn%d"), Index), FVector(X, -296.0f, 420.0f), Flat,
			FVector(1.3f, 0.04f, 1.1f), false, EHousePart::Wood, 1.0f);
		Part(*FString::Printf(TEXT("WindowGlassIn%d"), Index), FVector(X, -293.0f, 420.0f), Flat,
			FVector(0.98f, 0.02f, 0.82f), false, EHousePart::Glass, 1.0f);
	}
	Part(TEXT("SideWindowFrameIn"), FVector(-405.0f, -60.0f, 420.0f), Yaw90,
		FVector(1.1f, 0.04f, 1.3f), false, EHousePart::Wood, 1.0f);
	Part(TEXT("SideWindowGlassIn"), FVector(-402.5f, -60.0f, 420.0f), Yaw90,
		FVector(0.9f, 0.02f, 1.1f), false, EHousePart::Glass, 1.0f);
	Part(TEXT("BackWindowFrameIn"), FVector(250.0f, 505.0f, 430.0f), Flat,
		FVector(1.3f, 0.04f, 1.1f), false, EHousePart::Wood, 1.0f);
	Part(TEXT("BackWindowGlassIn"), FVector(250.0f, 502.0f, 430.0f), Flat,
		FVector(0.98f, 0.02f, 0.82f), false, EHousePart::Glass, 1.0f);

	// Front door casing inside.
	Part(TEXT("DoorInCasingL"), FVector(-176.0f, -294.5f, 376.0f), Flat, FVector(0.08f, 0.05f, 2.04f), false,
		EHousePart::Wood, 1.0f);
	Part(TEXT("DoorInCasingR"), FVector(-44.0f, -294.5f, 376.0f), Flat, FVector(0.08f, 0.05f, 2.04f), false,
		EHousePart::Wood, 1.0f);
	Part(TEXT("DoorInCasingTop"), FVector(-110.0f, -294.5f, 481.0f), Flat, FVector(1.4f, 0.05f, 0.12f), false,
		EHousePart::Wood, 1.0f);

	// Bedroom partition at y 170..190 with a 120 cm doorway at x 20..140.
	Part(TEXT("BedroomWallL"), FVector(-5.0f, 180.0f, 399.0f), Flat, FVector(0.5f, 0.2f, 2.5f), true,
		EHousePart::Trim, 1.0f);
	Part(TEXT("BedroomWallR"), FVector(275.0f, 180.0f, 399.0f), Flat, FVector(2.7f, 0.2f, 2.5f), true,
		EHousePart::Trim, 1.0f);
	Part(TEXT("BedroomWallHead"), FVector(80.0f, 180.0f, 499.0f), Flat, FVector(1.2f, 0.2f, 0.5f), true,
		EHousePart::Trim, 1.0f);
	Part(TEXT("BedroomCasingL"), FVector(14.0f, 168.0f, 376.0f), Flat, FVector(0.08f, 0.05f, 2.04f), false,
		EHousePart::Wood, 1.0f);
	Part(TEXT("BedroomCasingR"), FVector(146.0f, 168.0f, 376.0f), Flat, FVector(0.08f, 0.05f, 2.04f), false,
		EHousePart::Wood, 1.0f);
	Part(TEXT("BedroomCasingTop"), FVector(80.0f, 168.0f, 481.0f), Flat, FVector(1.4f, 0.05f, 0.12f), false,
		EHousePart::Wood, 1.0f);
	// Stepped infill above the partition closes it to the sloped ceiling.
	for (int32 Index = 0; Index < 8; ++Index)
	{
		const float BandTop = 524.0f + (Index + 1) * 13.25f;
		const float OuterX = (630.0f - BandTop) / 0.2586f;
		if (OuterX <= -30.0f)
		{
			continue;
		}
		Part(*FString::Printf(TEXT("BedroomWallStep%d"), Index),
			FVector((-30.0f + OuterX) * 0.5f, 180.0f, BandTop - 6.625f), Flat,
			FVector((OuterX + 30.0f) * 0.01f, 0.18f, 0.1325f), false, EHousePart::Trim, 1.0f);
	}

	// Bedroom west wall, full height to the high ceiling, so the rooms stay apart.
	Part(TEXT("BedroomWestWall"), FVector(-20.0f, 350.0f, 449.0f), Flat, FVector(0.2f, 3.2f, 3.5f), true,
		EHousePart::Trim, 1.0f);

	// Sloped cream ceiling under the roof, then dark beams and a fan.
	Part(TEXT("CeilingRight"), FVector(205.0f, 105.0f, 577.0f), FRotator(-14.5f, 0.0f, 0.0f),
		FVector(4.235f, 8.1f, 0.06f), false, EHousePart::Trim, 1.0f);
	Part(TEXT("CeilingLeft"), FVector(-205.0f, 105.0f, 577.0f), FRotator(14.5f, 0.0f, 0.0f),
		FVector(4.235f, 8.1f, 0.06f), false, EHousePart::Trim, 1.0f);
	Part(TEXT("RidgeBeam"), FVector(0.0f, 105.0f, 626.0f), Flat, FVector(0.24f, 8.2f, 0.24f), false,
		EHousePart::Roof, 1.0f);
	for (int32 Index = 0; Index < 4; ++Index)
	{
		const float Y = -180.0f + Index * 200.0f;
		Part(*FString::Printf(TEXT("RafterLeft%d"), Index), FVector(-205.0f, Y, 568.0f),
			FRotator(14.5f, 0.0f, 0.0f), FVector(4.24f, 0.12f, 0.12f), false, EHousePart::Roof, 1.0f);
		Part(*FString::Printf(TEXT("RafterRight%d"), Index), FVector(205.0f, Y, 568.0f),
			FRotator(-14.5f, 0.0f, 0.0f), FVector(4.24f, 0.12f, 0.12f), false, EHousePart::Roof, 1.0f);
	}
	for (int32 Index = 0; Index < 3; ++Index)
	{
		Part(*FString::Printf(TEXT("TieBeam%d"), Index),
			FVector(0.0f, -120.0f + Index * 240.0f, 590.0f), Flat,
			FVector(2.4f, 0.18f, 0.18f), false, EHousePart::Roof, 1.0f);
	}

	// Ceiling fan over the living room: stem, hub and four flat blades.
	Part(TEXT("FanStem"), FVector(250.0f, 40.0f, 549.0f), Flat, FVector(0.05f, 0.05f, 0.28f), false,
		EHousePart::Roof, 1.0f);
	Part(TEXT("FanHub"), FVector(250.0f, 40.0f, 536.0f), Flat, FVector(0.16f, 0.16f, 0.06f), false,
		EHousePart::Roof, 1.0f);
	for (int32 Index = 0; Index < 4; ++Index)
	{
		const float OffsetX = Index == 0 ? 43.0f : (Index == 1 ? -43.0f : 0.0f);
		const float OffsetY = Index == 2 ? 43.0f : (Index == 3 ? -43.0f : 0.0f);
		const bool bTurned = Index >= 2;
		Part(*FString::Printf(TEXT("FanBlade%d"), Index),
			FVector(250.0f + OffsetX, 40.0f + OffsetY, 531.0f),
			bTurned ? Yaw90 : Flat, FVector(0.86f, 0.16f, 0.02f), false, EHousePart::Wood, 1.0f);
	}

	// =====================================================================
	// KITCHEN - front left, open to the hall.
	// =====================================================================

	// Counter run along the front wall, with a sink under the window.
	Part(TEXT("KitchenCounter"), FVector(-290.0f, -270.0f, 315.0f), Flat, FVector(2.4f, 0.6f, 0.82f), true,
		EHousePart::Trim, 1.0f);
	Part(TEXT("KitchenWorktop"), FVector(-290.0f, -268.0f, 359.0f), Flat, FVector(2.42f, 0.66f, 0.06f), true,
		EHousePart::Trim, 1.0f);
	Part(TEXT("KitchenKick"), FVector(-290.0f, -255.0f, 278.0f), Flat, FVector(2.3f, 0.02f, 0.08f), false,
		EHousePart::Roof, 1.0f);
	for (int32 Index = 0; Index < 3; ++Index)
	{
		const float X = -350.0f + Index * 60.0f;
		Furn(*FString::Printf(TEXT("KitchenSeam%d"), Index),
			FVector(X, -239.5f, 315.0f), Flat, FVector(0.02f, 0.02f, 0.72f), false, LineMat);
		Furn(*FString::Printf(TEXT("KitchenHandle%d"), Index),
			FVector(X + 30.0f, -238.0f, 340.0f), Flat, FVector(0.22f, 0.04f, 0.04f), false, MetalMat);
	}
	Furn(TEXT("KitchenSink"), FVector(-245.0f, -270.0f, 362.2f), Flat, FVector(0.5f, 0.36f, 0.02f),
		false, MetalMat);
	Furn(TEXT("KitchenTap"), FVector(-245.0f, -290.0f, 372.0f), Flat, FVector(0.04f, 0.04f, 0.16f),
		false, MetalMat);
	Furn(TEXT("KitchenTapSpout"), FVector(-245.0f, -283.0f, 380.0f), Flat, FVector(0.14f, 0.04f, 0.04f),
		false, MetalMat);
	Furn(TEXT("KitchenKettle"), FVector(-330.0f, -270.0f, 370.0f), Flat, FVector(0.18f, 0.18f, 0.16f),
		false, MetalMat);

	// Green upper cupboard above the left half of the counter.
	Part(TEXT("KitchenUpper"), FVector(-360.0f, -281.0f, 455.0f), Flat, FVector(0.9f, 0.34f, 0.9f), false,
		EHousePart::Siding, 1.0f);
	Furn(TEXT("KitchenUpperSeam"), FVector(-360.0f, -263.5f, 455.0f), Flat, FVector(0.02f, 0.02f, 0.86f),
		false, LineMat);
	Furn(TEXT("KitchenUpperHandleL"), FVector(-393.0f, -263.0f, 425.0f), Flat, FVector(0.04f, 0.04f, 0.22f),
		false, MetalMat);
	Furn(TEXT("KitchenUpperHandleR"), FVector(-327.0f, -263.0f, 425.0f), Flat, FVector(0.04f, 0.04f, 0.22f),
		false, MetalMat);

	// Prep counter on the left wall, in front of the tall window.
	Part(TEXT("PrepCounter"), FVector(-383.0f, -60.0f, 315.0f), Flat, FVector(0.5f, 1.1f, 0.82f), true,
		EHousePart::Trim, 1.0f);
	Part(TEXT("PrepWorktop"), FVector(-383.0f, -60.0f, 359.0f), Flat, FVector(0.54f, 1.14f, 0.06f), true,
		EHousePart::Trim, 1.0f);
	Furn(TEXT("PrepSeam"), FVector(-357.5f, -60.0f, 315.0f), Flat, FVector(0.02f, 0.02f, 0.72f),
		false, LineMat);
	Furn(TEXT("PrepHandleA"), FVector(-356.5f, -85.0f, 340.0f), Flat, FVector(0.04f, 0.18f, 0.04f),
		false, MetalMat);
	Furn(TEXT("PrepHandleB"), FVector(-356.5f, -35.0f, 340.0f), Flat, FVector(0.04f, 0.18f, 0.04f),
		false, MetalMat);
	Part(TEXT("Plate1"), FVector(-392.0f, -40.0f, 373.0f), Flat, FVector(0.02f, 0.22f, 0.22f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("Plate2"), FVector(-392.0f, -20.0f, 373.0f), Flat, FVector(0.02f, 0.22f, 0.22f), false,
		EHousePart::Trim, 1.0f);

	// Metal fridge on the left wall, with a cupboard above and three magnets.
	Furn(TEXT("Fridge"), FVector(-377.0f, -200.0f, 364.0f), Flat, FVector(0.66f, 0.7f, 1.8f),
		true, MetalMat);
	Furn(TEXT("FridgeSplit"), FVector(-343.0f, -200.0f, 360.0f), Flat, FVector(0.02f, 0.72f, 0.02f),
		false, LineMat);
	Furn(TEXT("FridgeHandleTop"), FVector(-342.0f, -225.0f, 410.0f), Flat, FVector(0.04f, 0.04f, 0.34f),
		false, MetalMat);
	Furn(TEXT("FridgeHandleBottom"), FVector(-342.0f, -225.0f, 320.0f), Flat, FVector(0.04f, 0.04f, 0.34f),
		false, MetalMat);
	Furn(TEXT("FridgeMagnetSun"), FVector(-343.5f, -220.0f, 420.0f), Flat, FVector(0.01f, 0.07f, 0.07f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Sun"));
	Furn(TEXT("FridgeMagnetFabric"), FVector(-343.5f, -200.0f, 420.0f), Flat, FVector(0.01f, 0.07f, 0.07f),
		false, FabricMat);
	Furn(TEXT("FridgeMagnetLeaf"), FVector(-343.5f, -180.0f, 420.0f), Flat, FVector(0.01f, 0.07f, 0.07f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Leaf"));
	Part(TEXT("FridgeCupboard"), FVector(-393.0f, -200.0f, 480.0f), Flat, FVector(0.32f, 0.8f, 0.4f), false,
		EHousePart::Siding, 1.0f);
	Furn(TEXT("FridgeCupboardHandle"), FVector(-376.0f, -200.0f, 465.0f), Flat, FVector(0.04f, 0.3f, 0.04f),
		false, MetalMat);

	// =====================================================================
	// LIVING ROOM - front right, around the screen wall.
	// =====================================================================

	Furn(TEXT("CouchBase"), FVector(250.0f, 95.0f, 296.0f), Flat, FVector(2.2f, 0.85f, 0.44f),
		true, CouchMat);
	Furn(TEXT("CouchBack"), FVector(250.0f, 132.0f, 332.0f), Flat, FVector(2.2f, 0.16f, 0.72f),
		true, CouchMat);
	Furn(TEXT("CouchArmL"), FVector(145.0f, 95.0f, 305.0f), Flat, FVector(0.16f, 0.85f, 0.62f),
		false, CouchMat);
	Furn(TEXT("CouchArmR"), FVector(355.0f, 95.0f, 305.0f), Flat, FVector(0.16f, 0.85f, 0.62f),
		false, CouchMat);
	for (int32 Index = 0; Index < 3; ++Index)
	{
		Furn(*FString::Printf(TEXT("SeatCushion%d"), Index),
			FVector(195.0f + Index * 55.0f, 90.0f, 324.0f), Flat, FVector(0.66f, 0.7f, 0.12f),
			false, CouchMat);
		Furn(*FString::Printf(TEXT("BackCushion%d"), Index),
			FVector(195.0f + Index * 55.0f, 120.0f, 346.0f), Flat, FVector(0.66f, 0.14f, 0.42f),
			false, CouchMat);
	}
	Furn(TEXT("CouchPillowL"), FVector(180.0f, 106.0f, 344.0f), Flat, FVector(0.4f, 0.12f, 0.36f),
		false, FabricMat);
	Furn(TEXT("CouchPillowR"), FVector(320.0f, 106.0f, 344.0f), Flat, FVector(0.4f, 0.12f, 0.36f),
		false, BambooMat);

	// Bamboo screen wall behind the couch.
	for (int32 Index = 0; Index < 3; ++Index)
	{
		Furn(*FString::Printf(TEXT("ScreenPanel%d"), Index),
			FVector(170.0f + Index * 90.0f, 152.0f, 364.0f), Flat, FVector(0.9f, 0.05f, 1.8f),
			false, BambooMat);
	}
	for (int32 Index = 0; Index < 4; ++Index)
	{
		Part(*FString::Printf(TEXT("ScreenPost%d"), Index),
			FVector(125.0f + Index * 90.0f, 152.0f, 366.0f), Flat, FVector(0.06f, 0.06f, 1.84f), false,
			EHousePart::Wood, 1.0f);
	}

	// Coffee table with two bottles and a controller.
	Part(TEXT("CoffeeTableTop"), FVector(250.0f, 25.0f, 310.0f), Flat, FVector(1.4f, 0.75f, 0.08f), true,
		EHousePart::Wood, 1.02f);
	for (int32 Index = 0; Index < 4; ++Index)
	{
		const float LegX = Index < 2 ? -55.0f : 55.0f;
		const float LegY = (Index % 2 == 0) ? -30.0f : 30.0f;
		Part(*FString::Printf(TEXT("CoffeeLeg%d"), Index),
			FVector(250.0f + LegX, 25.0f + LegY, 290.0f), Flat, FVector(0.08f, 0.08f, 0.32f), false,
			EHousePart::Wood, 1.0f);
	}
	Furn(TEXT("BottleTall"), FVector(215.0f, 35.0f, 328.0f), Flat, FVector(0.08f, 0.08f, 0.26f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Glass"));
	Furn(TEXT("BottleShort"), FVector(235.0f, 18.0f, 323.0f), Flat, FVector(0.07f, 0.07f, 0.18f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Roof"));
	Furn(TEXT("Controller"), FVector(285.0f, 15.0f, 317.0f), Flat, FVector(0.22f, 0.12f, 0.04f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Roof"));

	// Floor lamp at the couch end.
	Furn(TEXT("LampBase"), FVector(385.0f, 50.0f, 278.0f), Flat, FVector(0.34f, 0.34f, 0.04f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Roof"));
	Furn(TEXT("LampStem"), FVector(385.0f, 50.0f, 360.0f), Flat, FVector(0.05f, 0.05f, 1.6f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Roof"));
	Furn(TEXT("LampShade"), FVector(385.0f, 50.0f, 450.0f), Flat, FVector(0.5f, 0.5f, 0.4f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Sun"));

	// Framed print on the east wall.
	Part(TEXT("PictureFrame"), FVector(405.0f, -80.0f, 400.0f), Flat, FVector(0.03f, 0.78f, 0.98f), false,
		EHousePart::Wood, 1.04f);
	Furn(TEXT("PictureArt"), FVector(403.2f, -80.0f, 400.0f), Flat, FVector(0.02f, 0.6f, 0.8f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Sand"));

	// Hanging plant by the ridge.
	Furn(TEXT("PlantStem"), FVector(-40.0f, 120.0f, 590.0f), Flat, FVector(0.02f, 0.02f, 0.6f),
		false, LineMat);
	Furn(TEXT("PlantPot"), FVector(-40.0f, 120.0f, 550.0f), Flat, FVector(0.22f, 0.22f, 0.2f),
		false, BambooMat);
	for (int32 Index = 0; Index < 3; ++Index)
	{
		const float Yaw = Index * 60.0f;
		Furn(*FString::Printf(TEXT("PlantLeaf%d"), Index), FVector(-40.0f, 120.0f, 530.0f),
			FRotator(0.0f, Yaw, 0.0f), FVector(0.5f, 0.08f, 0.3f), false,
			TEXT("/Game/ViceVersa/Materials/MI_VV_Leaf"));
	}

	// =====================================================================
	// BEDROOM - back right, behind the partition.
	// =====================================================================

	Part(TEXT("BedFrame"), FVector(250.0f, 410.0f, 288.0f), Flat, FVector(1.5f, 2.0f, 0.28f), true,
		EHousePart::Wood, 1.02f);
	Part(TEXT("BedMattress"), FVector(250.0f, 410.0f, 310.0f), Flat, FVector(1.44f, 1.9f, 0.16f), false,
		EHousePart::Trim, 1.0f);
	Furn(TEXT("BedBlanket"), FVector(250.0f, 390.0f, 322.0f), Flat, FVector(1.48f, 1.5f, 0.06f),
		false, FabricMat);
	Furn(TEXT("BedBlanketFold"), FVector(250.0f, 320.0f, 325.0f), Flat, FVector(1.48f, 0.3f, 0.08f),
		false, FabricMat);
	Part(TEXT("BedPillowL"), FVector(215.0f, 480.0f, 326.0f), Flat, FVector(0.55f, 0.3f, 0.12f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("BedPillowR"), FVector(285.0f, 480.0f, 326.0f), Flat, FVector(0.55f, 0.3f, 0.12f), false,
		EHousePart::Trim, 1.0f);
	Part(TEXT("BedHeadboard"), FVector(250.0f, 504.0f, 332.0f), Flat, FVector(1.6f, 0.1f, 0.72f), true,
		EHousePart::Wood, 1.02f);

	// Window blinds above the bed.
	for (int32 Index = 0; Index < 6; ++Index)
	{
		Part(*FString::Printf(TEXT("Blind%d"), Index),
			FVector(250.0f, 499.0f, 382.0f + Index * 14.0f), Flat,
			FVector(1.12f, 0.02f, 0.07f), false, EHousePart::Trim, 1.0f);
	}

	// Dresser on the east wall.
	Part(TEXT("Dresser"), FVector(385.0f, 330.0f, 325.0f), Flat, FVector(0.5f, 1.2f, 1.0f), true,
		EHousePart::Wood, 1.02f);
	for (int32 Index = 0; Index < 3; ++Index)
	{
		const float Z = 300.0f + Index * 25.0f;
		Furn(*FString::Printf(TEXT("DresserLine%d"), Index),
			FVector(359.5f, 330.0f, Z), Flat, FVector(0.02f, 1.1f, 0.02f), false, LineMat);
		Furn(*FString::Printf(TEXT("DresserHandle%d"), Index),
			FVector(358.5f, 330.0f, Z), Flat, FVector(0.04f, 0.24f, 0.04f), false, MetalMat);
	}

	// =====================================================================
	// BACK HALL - white back door, bench, coat rail, side door.
	// =====================================================================

	// The back door hangs on the -X jamb and swings into the hall.
	UStaticMeshComponent* BackDoor = Part(TEXT("BackDoor"), FVector(-110.0f, 506.0f, 374.0f), Flat,
		FVector(0.9f, 0.06f, 2.0f), false, EHousePart::Trim, 1.0f);
	Door(BackDoor, FVector(-110.0f, 506.0f, 374.0f), 0.0f, -95.0f, -1.0f);
	Part(TEXT("BackDoorCasingL"), FVector(-157.0f, 505.0f, 379.0f), Flat, FVector(0.08f, 0.08f, 2.12f), false,
		EHousePart::Wood, 1.0f);
	Part(TEXT("BackDoorCasingR"), FVector(-63.0f, 505.0f, 379.0f), Flat, FVector(0.08f, 0.08f, 2.12f), false,
		EHousePart::Wood, 1.0f);
	Part(TEXT("BackDoorCasingTop"), FVector(-110.0f, 505.0f, 481.0f), Flat, FVector(1.06f, 0.08f, 0.12f), false,
		EHousePart::Wood, 1.0f);
	Part(TEXT("BackDoorWindow"), FVector(-110.0f, 503.0f, 445.0f), Flat, FVector(0.5f, 0.02f, 0.42f), false,
		EHousePart::Glass, 1.0f);
	Furn(TEXT("BackDoorMullionV"), FVector(-110.0f, 502.0f, 445.0f), Flat, FVector(0.02f, 0.02f, 0.42f),
		false, LineMat);
	Furn(TEXT("BackDoorMullionH"), FVector(-110.0f, 502.0f, 445.0f), Flat, FVector(0.5f, 0.02f, 0.02f),
		false, LineMat);
	Furn(TEXT("BackDoorKnob"), FVector(-68.0f, 502.0f, 350.0f), Flat, FVector(0.07f, 0.07f, 0.07f),
		false, MetalMat);

	// The side door hangs on the -Y jamb and swings into the room.
	UStaticMeshComponent* SideDoor = Part(TEXT("SideDoor"), FVector(-406.0f, 380.0f, 374.0f), Flat,
		FVector(0.06f, 0.8f, 2.0f), false, EHousePart::Trim, 1.0f);
	Door(SideDoor, FVector(-406.0f, 380.0f, 374.0f), 0.0f, -95.0f, -1.0f);
	Part(TEXT("SideDoorCasingL"), FVector(-405.0f, 337.0f, 379.0f), Flat, FVector(0.08f, 0.08f, 2.12f), false,
		EHousePart::Wood, 1.0f);
	Part(TEXT("SideDoorCasingR"), FVector(-405.0f, 423.0f, 379.0f), Flat, FVector(0.08f, 0.08f, 2.12f), false,
		EHousePart::Wood, 1.0f);
	Part(TEXT("SideDoorCasingTop"), FVector(-405.0f, 380.0f, 481.0f), Flat, FVector(0.08f, 0.94f, 0.12f), false,
		EHousePart::Wood, 1.0f);
	Furn(TEXT("SideDoorKnob"), FVector(-403.0f, 412.0f, 350.0f), Flat, FVector(0.06f, 0.06f, 0.06f),
		false, MetalMat);

	Part(TEXT("HallBench"), FVector(-385.0f, 240.0f, 316.0f), Flat, FVector(0.5f, 1.2f, 0.08f), true,
		EHousePart::Wood, 1.02f);
	for (int32 Index = 0; Index < 4; ++Index)
	{
		const float LegX = (Index % 2 == 0) ? -405.0f : -365.0f;
		const float LegY = Index < 2 ? 190.0f : 290.0f;
		Part(*FString::Printf(TEXT("BenchLeg%d"), Index),
			FVector(LegX, LegY, 293.0f), Flat, FVector(0.06f, 0.06f, 0.38f), false,
			EHousePart::Wood, 1.0f);
	}
	Furn(TEXT("CoatRail"), FVector(-407.0f, 240.0f, 430.0f), Flat, FVector(0.03f, 1.2f, 0.08f),
		false, TEXT("/Game/ViceVersa/Materials/MI_VV_Wood"));
	for (int32 Index = 0; Index < 3; ++Index)
	{
		Furn(*FString::Printf(TEXT("CoatHook%d"), Index),
			FVector(-404.0f, 200.0f + Index * 40.0f, 418.0f), Flat, FVector(0.06f, 0.05f, 0.1f),
			false, MetalMat);
	}
	Furn(TEXT("HallMat"), FVector(-110.0f, 460.0f, 276.0f), Flat, FVector(0.7f, 0.4f, 0.02f),
		false, BambooMat);
}

UStaticMeshComponent* AViceVersaBeachHouse::MakePart(const TCHAR* Name, UStaticMesh* Mesh,
	const FVector& Location, const FRotator& Rotation, const FVector& Scale, bool bCollision, EHousePart Kind)
{
	UStaticMeshComponent* Made = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	Made->SetupAttachment(Root);
	Made->SetStaticMesh(Mesh);
	Made->SetRelativeLocation(Location);
	Made->SetRelativeRotation(Rotation);
	Made->SetRelativeScale3D(Scale);
	Made->SetMobility(EComponentMobility::Movable);
	Made->SetCollisionEnabled(bCollision ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	if (bCollision)
	{
		Made->SetCollisionProfileName(TEXT("BlockAll"));
	}
	Made->SetCastShadow(false);

	Parts.Add(Made);
	PartKinds.Add(static_cast<uint8>(Kind));
	return Made;
}

void AViceVersaBeachHouse::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyMaterials();

	// Knob and its round plate ride on the door leaf, so the player-character
	// swing carries them as well. They are made here, not in the constructor:
	// Live Coding patches this function but never rebuilds the class default
	// object, so a placed house picks the knob up at its next construction
	// instead of needing an editor restart.
	UStaticMeshComponent* Panel = nullptr;
	bool bHaveKnob = false;
	for (UActorComponent* Component : GetComponents())
	{
		if (Component == nullptr)
		{
			continue;
		}
		const FName Name = Component->GetFName();
		bHaveKnob = bHaveKnob || Name == TEXT("DoorKnob");
		if (Name == TEXT("DoorPanel"))
		{
			Panel = Cast<UStaticMeshComponent>(Component);
		}
	}
	if (Panel == nullptr || bHaveKnob)
	{
		return;
	}

	UStaticMesh* Cylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UMaterialInterface* Metal = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Game/ViceVersa/Materials/MI_VV_Metal"));

	// A child of the leaf inherits the leaf scale, so the offsets below are divided
	// by it. The knob keeps an absolute scale instead, so it stays round instead of
	// being squashed by the very different thickness and width of the leaf.
	const FVector Leaf = Panel->GetRelativeScale3D();
	const float LeafX = FMath::Max(Leaf.X, 0.01f);
	const float LeafY = FMath::Max(Leaf.Y, 0.01f);
	const float LeafZ = FMath::Max(Leaf.Z, 0.01f);

	// Leaf space: X is its 6 cm thickness, Y its 110 cm width, Z its height.
	auto AddKnobPart = [this, Panel, Cylinder, Metal, LeafX, LeafY, LeafZ](const TCHAR* Name, float OutCm,
		float DiameterCm, float ThicknessCm)
	{
		UStaticMeshComponent* Made = NewObject<UStaticMeshComponent>(this, Name);
		if (Cylinder != nullptr)
		{
			Made->SetStaticMesh(Cylinder);
		}
		Made->SetMobility(EComponentMobility::Movable);
		// 46 cm from the leaf centre toward the free edge, 5 cm below its middle.
		Made->SetRelativeLocation(FVector(-OutCm / LeafX, -46.0f / LeafY, -5.0f / LeafZ));
		// Pitch 90 lays the cylinder on its side, so its axis points out of the leaf.
		Made->SetRelativeRotation(FRotator(90.0f, 0.0f, 0.0f));
		Made->SetAbsolute(false, false, true);
		Made->SetRelativeScale3D(FVector(DiameterCm / 100.0f, DiameterCm / 100.0f, ThicknessCm / 100.0f));
		Made->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Made->SetCastShadow(false);
		if (Metal != nullptr)
		{
			Made->SetMaterial(0, Metal);
		}
		Made->SetupAttachment(Panel);
		Made->RegisterComponent();
		AddInstanceComponent(Made);
	};

	// Round plate flush on the leaf, then the knob itself, 7 cm across and 3.5 cm deep.
	AddKnobPart(TEXT("DoorKnobRose"), 3.5f, 9.0f, 0.8f);
	AddKnobPart(TEXT("DoorKnob"), 5.5f, 7.0f, 3.5f);
}

void AViceVersaBeachHouse::ApplyMaterials()
{
	UMaterialInterface* House = LoadObject<UMaterialInterface>(nullptr, *HouseMaterial);
	UMaterialInterface* Siding = LoadObject<UMaterialInterface>(nullptr, *SidingMaterial);
	UMaterialInterface* Trim = LoadObject<UMaterialInterface>(nullptr, *TrimMaterial);
	UMaterialInterface* Roof = LoadObject<UMaterialInterface>(nullptr, *RoofMaterial);
	UMaterialInterface* Wood = LoadObject<UMaterialInterface>(nullptr, *WoodMaterial);
	UMaterialInterface* Glass = LoadObject<UMaterialInterface>(nullptr, *GlassMaterial);
	UMaterialInterface* Shadow = LoadObject<UMaterialInterface>(nullptr, *ShadowMaterial);

	UMaterialInterface* Palette[6] = { House, Trim, Roof, Wood, Glass, Siding };
	for (int32 Index = 0; Index < Parts.Num() && Index < PartKinds.Num(); ++Index)
	{
		UStaticMeshComponent* Part = Parts[Index];
		const int32 Kind = PartKinds[Index];
		if (Part && Kind < 6 && Palette[Kind])
		{
			Part->SetMaterial(0, Palette[Kind]);
		}
	}

	if (ShadowSlab && Shadow)
	{
		ShadowSlab->SetMaterial(0, Shadow);
	}
}
