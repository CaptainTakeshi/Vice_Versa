#include "ViceVersaLookTest.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

AViceVersaLookTest::AViceVersaLookTest()
{
	PrimaryActorTick.bCanEverTick = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ConeFinder(TEXT("/Engine/BasicShapes/Cone.Cone"));

	UStaticMesh* Cube = CubeFinder.Object;
	UStaticMesh* Cylinder = CylinderFinder.Object;
	UStaticMesh* Cone = ConeFinder.Object;

	// One chunky, slightly crooked box in the house colour.
	Box = MakePart(Root, TEXT("Box"), Cube,
		FVector(-160.0, -40.0, 100.0), FRotator(0.0, 3.0, 1.2), FVector(2.05, 1.94, 2.0), true);

	// Hard offset shadow, cut as a thin slab of darker paper.
	UStaticMeshComponent* BoxShadow = MakePart(Root, TEXT("BoxShadow"), Cube,
		FVector(-230.0, -120.0, 0.7), FRotator(0.0, 3.0, 0.0), FVector(2.4, 2.15, 0.012), false);
	if (BoxShadow)
	{
		BoxShadow->SetCastShadow(false);
		Shadows.Add(BoxShadow);
	}

	// One palm: crooked trunk, seven flat cone blades, paper shadow.
	PalmRoot = CreateDefaultSubobject<USceneComponent>(TEXT("PalmRoot"));
	PalmRoot->SetupAttachment(Root);
	PalmRoot->SetRelativeLocation(FVector(420.0, 260.0, 0.0));
	PalmRoot->SetRelativeRotation(FRotator(0.0, 12.0, 2.0));

	PalmTrunk = MakePart(PalmRoot, TEXT("PalmTrunk"), Cylinder,
		FVector(0.0, 0.0, 150.0), FRotator::ZeroRotator, FVector(0.30, 0.30, 3.0), false);

	UStaticMeshComponent* PalmShadow = MakePart(Root, TEXT("PalmShadow"), Cylinder,
		FVector(350.0, 180.0, 0.7), FRotator(0.0, 12.0, 0.0), FVector(2.2, 1.5, 0.008), false);
	if (PalmShadow)
	{
		PalmShadow->SetCastShadow(false);
		Shadows.Add(PalmShadow);
	}

	for (int32 Index = 0; Index < 7; ++Index)
	{
		USceneComponent* Pivot = CreateDefaultSubobject<USceneComponent>(*FString::Printf(TEXT("FrondPivot%d"), Index));
		Pivot->SetupAttachment(PalmRoot);
		Pivot->SetRelativeLocation(FVector(0.0, 0.0, 295.0));
		Pivot->SetRelativeRotation(FRotator(-112.0 - (Index % 3) * 6.0, Index * 51.43f + 8.0, 0.0));

		UStaticMeshComponent* Frond = MakePart(Pivot, *FString::Printf(TEXT("Frond%d"), Index), Cone,
			FVector(0.0, 0.0, 130.0), FRotator::ZeroRotator, FVector(0.34, 0.07, 2.6), false);
		if (Frond)
		{
			Fronds.Add(Frond);
		}
	}
}

UStaticMeshComponent* AViceVersaLookTest::MakePart(USceneComponent* Parent, const TCHAR* Name, UStaticMesh* Mesh,
	const FVector& Location, const FRotator& Rotation, const FVector& Scale, bool bCollision)
{
	UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	Part->SetupAttachment(Parent);
	Part->SetStaticMesh(Mesh);
	Part->SetRelativeLocation(Location);
	Part->SetRelativeRotation(Rotation);
	Part->SetRelativeScale3D(Scale);
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetCollisionEnabled(bCollision ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	if (bCollision)
	{
		Part->SetCollisionProfileName(TEXT("BlockAll"));
	}
	return Part;
}

void AViceVersaLookTest::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyMaterials();
}

void AViceVersaLookTest::ApplyMaterials()
{
	UMaterialInterface* House = LoadObject<UMaterialInterface>(nullptr, *HouseMaterial);
	UMaterialInterface* Wood = LoadObject<UMaterialInterface>(nullptr, *WoodMaterial);
	UMaterialInterface* Leaf = LoadObject<UMaterialInterface>(nullptr, *LeafMaterial);
	UMaterialInterface* Shadow = LoadObject<UMaterialInterface>(nullptr, *ShadowMaterial);

	if (Box && House)
	{
		Box->SetMaterial(0, House);
	}
	if (PalmTrunk && Wood)
	{
		PalmTrunk->SetMaterial(0, Wood);
	}
	if (Leaf)
	{
		for (UStaticMeshComponent* Frond : Fronds)
		{
			if (Frond)
			{
				Frond->SetMaterial(0, Leaf);
			}
		}
	}
	if (Shadow)
	{
		for (UStaticMeshComponent* Slab : Shadows)
		{
			if (Slab)
			{
				Slab->SetMaterial(0, Shadow);
			}
		}
	}
}
