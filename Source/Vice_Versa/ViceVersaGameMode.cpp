#include "ViceVersaGameMode.h"

#include "Engine/World.h"
#include "EngineUtils.h"
#include "ViceVersaDayNightCycle.h"
#include "ViceVersaPlayerCharacter.h"

void VVStartPerfCaptureIfRequested(UWorld* World);

AViceVersaGameMode::AViceVersaGameMode()
{
	DefaultPawnClass = AViceVersaPlayerCharacter::StaticClass();
}

void AViceVersaGameMode::BeginPlay()
{
	Super::BeginPlay();

	// The level normally holds VV_DayNightCycle. Spawn one when it does not, so
	// Play always shows the day and night loop.
	UWorld* World = GetWorld();
	if (World == nullptr)
	{
		return;
	}

	VVStartPerfCaptureIfRequested(World);

	for (TActorIterator<AViceVersaDayNightCycle> It(World); It; ++It)
	{
		if (IsValid(*It))
		{
			return;
		}
	}

	World->SpawnActor<AViceVersaDayNightCycle>(AViceVersaDayNightCycle::StaticClass(), FTransform::Identity);
	UE_LOG(LogTemp, Display, TEXT("ViceVersa cycle: spawned by the game mode"));
}
