#include "ViceVersaPedestrian.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// The actor origin is at the feet, so the ground trace can snap the actor
	// itself and every part is measured up from the sand.
	constexpr float HipHeight = 52.0f;
	constexpr float ShoulderHeight = 126.0f;
	constexpr float StopForever = 100000.0f;
}

AViceVersaPedestrian::AViceVersaPedestrian()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);
	Root->SetMobility(EComponentMobility::Movable);

	// The bob moves this holder, so the legs stay planted while the body rises.
	Body = CreateDefaultSubobject<USceneComponent>(TEXT("Body"));
	Body->SetupAttachment(Root);
	Body->SetMobility(EComponentMobility::Movable);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	UStaticMesh* Cube = CubeFinder.Object;
	UStaticMesh* Sphere = SphereFinder.Object;

	// A flat chest card, 12 cm thick and 46 cm wide. The face looks along +X.
	Torso = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Torso"));
	Torso->SetupAttachment(Body);
	Torso->SetStaticMesh(Cube);
	Torso->SetRelativeLocation(FVector(0.0f, 0.0f, 93.0f));
	Torso->SetRelativeScale3D(FVector(0.12f, 0.46f, 0.82f));
	Torso->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Torso->SetCastShadow(false);
	Torso->SetMobility(EComponentMobility::Movable);

	Head = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Head"));
	Head->SetupAttachment(Body);
	Head->SetStaticMesh(Sphere);
	Head->SetRelativeLocation(FVector(0.0f, 0.0f, 151.0f));
	Head->SetRelativeScale3D(FVector(0.34f));
	Head->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Head->SetCastShadow(false);
	Head->SetMobility(EComponentMobility::Movable);

	// Legs hang from hip pivots and swing on the pitch axis.
	HipLeft = CreateDefaultSubobject<USceneComponent>(TEXT("HipLeft"));
	HipLeft->SetupAttachment(Root);
	HipLeft->SetRelativeLocation(FVector(0.0f, -11.0f, HipHeight));
	HipLeft->SetMobility(EComponentMobility::Movable);

	HipRight = CreateDefaultSubobject<USceneComponent>(TEXT("HipRight"));
	HipRight->SetupAttachment(Root);
	HipRight->SetRelativeLocation(FVector(0.0f, 11.0f, HipHeight));
	HipRight->SetMobility(EComponentMobility::Movable);

	LegLeft = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LegLeft"));
	LegLeft->SetupAttachment(HipLeft);
	LegLeft->SetStaticMesh(Cube);
	LegLeft->SetRelativeLocation(FVector(0.0f, 0.0f, -25.0f));
	LegLeft->SetRelativeScale3D(FVector(0.12f, 0.12f, 0.5f));
	LegLeft->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	LegLeft->SetCastShadow(false);
	LegLeft->SetMobility(EComponentMobility::Movable);

	LegRight = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LegRight"));
	LegRight->SetupAttachment(HipRight);
	LegRight->SetStaticMesh(Cube);
	LegRight->SetRelativeLocation(FVector(0.0f, 0.0f, -25.0f));
	LegRight->SetRelativeScale3D(FVector(0.12f, 0.12f, 0.5f));
	LegRight->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	LegRight->SetCastShadow(false);
	LegRight->SetMobility(EComponentMobility::Movable);

	// Arms hang beside the chest and swing against the legs.
	ShoulderLeft = CreateDefaultSubobject<USceneComponent>(TEXT("ShoulderLeft"));
	ShoulderLeft->SetupAttachment(Body);
	ShoulderLeft->SetRelativeLocation(FVector(0.0f, -29.0f, ShoulderHeight));
	ShoulderLeft->SetMobility(EComponentMobility::Movable);

	ShoulderRight = CreateDefaultSubobject<USceneComponent>(TEXT("ShoulderRight"));
	ShoulderRight->SetupAttachment(Body);
	ShoulderRight->SetRelativeLocation(FVector(0.0f, 29.0f, ShoulderHeight));
	ShoulderRight->SetMobility(EComponentMobility::Movable);

	ArmLeft = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ArmLeft"));
	ArmLeft->SetupAttachment(ShoulderLeft);
	ArmLeft->SetStaticMesh(Cube);
	ArmLeft->SetRelativeLocation(FVector(0.0f, 0.0f, -22.5f));
	ArmLeft->SetRelativeScale3D(FVector(0.09f, 0.09f, 0.45f));
	ArmLeft->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ArmLeft->SetCastShadow(false);
	ArmLeft->SetMobility(EComponentMobility::Movable);

	ArmRight = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ArmRight"));
	ArmRight->SetupAttachment(ShoulderRight);
	ArmRight->SetStaticMesh(Cube);
	ArmRight->SetRelativeLocation(FVector(0.0f, 0.0f, -22.5f));
	ArmRight->SetRelativeScale3D(FVector(0.09f, 0.09f, 0.45f));
	ArmRight->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ArmRight->SetCastShadow(false);
	ArmRight->SetMobility(EComponentMobility::Movable);

	ApplyMaterials();
}

void AViceVersaPedestrian::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyMaterials();
}

void AViceVersaPedestrian::ApplyMaterials()
{
	UMaterialInterface* Shirt = LoadObject<UMaterialInterface>(nullptr, *ShirtMaterial);
	UMaterialInterface* Pants = LoadObject<UMaterialInterface>(nullptr, *PantsMaterial);
	UMaterialInterface* Skin = LoadObject<UMaterialInterface>(nullptr, *SkinMaterial);

	if (Shirt)
	{
		if (Torso)
		{
			Torso->SetMaterial(0, Shirt);
		}
		if (ArmLeft)
		{
			ArmLeft->SetMaterial(0, Shirt);
		}
		if (ArmRight)
		{
			ArmRight->SetMaterial(0, Shirt);
		}
	}
	if (Pants)
	{
		if (LegLeft)
		{
			LegLeft->SetMaterial(0, Pants);
		}
		if (LegRight)
		{
			LegRight->SetMaterial(0, Pants);
		}
	}
	if (Skin && Head)
	{
		Head->SetMaterial(0, Skin);
	}
}

void AViceVersaPedestrian::SetRoute(const TArray<FVector>& InRoute, bool bInLoop)
{
	Route = InRoute;
	bLoopRoute = bInLoop;
	RouteIndex = 0;
	StopLeft = 0.0f;
	WalkBlend = 0.0f;
}

void AViceVersaPedestrian::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	bool bWalking = false;
	if (Route.Num() > 0)
	{
		if (StopLeft > 0.0f)
		{
			StopLeft -= DeltaSeconds;
		}
		else
		{
			FVector Delta = Route[RouteIndex] - GetActorLocation();
			Delta.Z = 0.0f;
			if (Delta.SizeSquared() < FMath::Square(55.0f))
			{
				if (bLoopRoute)
				{
					RouteIndex = (RouteIndex + 1) % Route.Num();
				}
				else if (RouteIndex + 1 < Route.Num())
				{
					++RouteIndex;
				}
				else
				{
					StopLeft = StopForever;
				}
				if (StopLeft < StopForever)
				{
					StopLeft = StopTime;
				}
			}
			else
			{
				const float TargetYaw = Delta.Rotation().Yaw;
				const float YawError = FMath::FindDeltaAngleDegrees(
					GetActorRotation().Yaw, TargetYaw);
				const float Step = FMath::Clamp(YawError,
					-TurnRate * DeltaSeconds, TurnRate * DeltaSeconds);
				SetActorRotation(FRotator(0.0f, GetActorRotation().Yaw + Step, 0.0f));

				// Turn on the spot for a big change of direction, then walk.
				if (FMath::Abs(YawError) < 70.0f)
				{
					AddActorWorldOffset(GetActorForwardVector() * WalkSpeed * DeltaSeconds, false);
					bWalking = true;
					WalkPhase += DeltaSeconds * WalkSpeed / 20.0f;
				}
			}
		}
	}

	FollowGround();

	WalkBlend = FMath::FInterpTo(WalkBlend, bWalking ? 1.0f : 0.0f, DeltaSeconds, 10.0f);
	Animate();
}

void AViceVersaPedestrian::FollowGround()
{
	UWorld* World = GetWorld();
	if (World == nullptr)
	{
		return;
	}

	const FVector Location = GetActorLocation();
	FHitResult Ground;
	FCollisionQueryParams Params(FName(TEXT("ViceVersaPedestrianGround")), false, this);
	if (World->LineTraceSingleByChannel(Ground, Location + FVector(0.0f, 0.0f, 120.0f),
		Location - FVector(0.0f, 0.0f, 200.0f), ECC_Visibility, Params))
	{
		SetActorLocation(FVector(Location.X, Location.Y, Ground.ImpactPoint.Z), false);
	}
}

void AViceVersaPedestrian::Animate()
{
	const float Swing = FMath::Sin(WalkPhase) * 38.0f * WalkBlend;
	if (HipLeft)
	{
		HipLeft->SetRelativeRotation(FRotator(Swing, 0.0f, 0.0f));
	}
	if (HipRight)
	{
		HipRight->SetRelativeRotation(FRotator(-Swing, 0.0f, 0.0f));
	}
	if (ShoulderLeft)
	{
		ShoulderLeft->SetRelativeRotation(FRotator(-Swing * 0.75f, 0.0f, 0.0f));
	}
	if (ShoulderRight)
	{
		ShoulderRight->SetRelativeRotation(FRotator(Swing * 0.75f, 0.0f, 0.0f));
	}
	if (Body)
	{
		const float Bob = FMath::Abs(FMath::Cos(WalkPhase)) * 2.5f * WalkBlend;
		Body->SetRelativeLocation(FVector(0.0f, 0.0f, Bob));
	}
}
