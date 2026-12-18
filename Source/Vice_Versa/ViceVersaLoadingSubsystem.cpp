#include "ViceVersaLoadingSubsystem.h"

#include "Blueprint/UserWidget.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "HAL/PlatformMisc.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "UObject/UObjectGlobals.h"
#include "ViceVersaLoadingScreen.h"
#include "VVGameOptions.h"
#include "Widgets/SWidget.h"

namespace
{
const TCHAR* const ScreenClassPath = TEXT("/Game/ViceVersa/UI/WBP_LoadingScreen.WBP_LoadingScreen_C");

void CardForMap(const FString& MapPath, FText& OutChapter, FText& OutTitle)
{
	FString Name = FPaths::GetCleanFilename(MapPath);
	if (Name.Contains(TEXT("L_ViceVersa")))
	{
		OutChapter = FText::FromString(TEXT("EPISODE 1"));
		OutTitle = FText::FromString(TEXT("GONE FISHING"));
		return;
	}

	Name.RemoveFromStart(TEXT("L_"));
	Name.ReplaceInline(TEXT("_"), TEXT(" "));
	OutChapter = FText::FromString(TEXT("VICE VERSA"));
	OutTitle = FText::FromString(Name.ToUpper());
}
} // namespace

void UViceVersaLoadingSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	// The graphics API is fixed when the process starts, so a saved choice opens a new process.
	if (!GIsEditor)
	{
		const bool bExplicit = VVOptions::HasExplicitAPI();
		int32 Pref = 0;
		if (!bExplicit && GDynamicRHI
			&& GConfig->GetInt(TEXT("ViceVersa.GameSettings"), TEXT("GraphicsAPI"), Pref, GGameUserSettingsIni)
			&& (Pref == 0 || Pref == 1))
		{
			const int32 Running = VVOptions::RunningAPI();
			if (Running != Pref)
			{
				if (VVOptions::RelaunchWithAPI(Pref))
				{
					UE_LOG(LogTemp, Display, TEXT("ViceVersa graphics API: saved %s, starting a new process"),
						Pref == 0 ? TEXT("Vulkan") : TEXT("DirectX 12"));
					FPlatformMisc::RequestExit(true);
					return;
				}
				UE_LOG(LogTemp, Warning, TEXT("ViceVersa graphics API: could not start a new process for the saved API"));
			}
		}
	}

	PostLoadHandle = FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(
		this, &UViceVersaLoadingSubsystem::HandlePostLoadMap);

	// Warm the card and its four plates during play, so the first travel is instant.
	if (UAssetManager* Manager = UAssetManager::GetIfInitialized())
	{
		WarmScreen = Manager->GetStreamableManager().RequestAsyncLoad(
			FSoftObjectPath(FString(ScreenClassPath)));
	}
}

void UViceVersaLoadingSubsystem::Deinitialize()
{
	FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(PostLoadHandle);
	WarmMap.Reset();
	WarmScreen.Reset();
	RemoveScreen();
	Super::Deinitialize();
}

void UViceVersaLoadingSubsystem::TravelToMap(const FString& MapPath)
{
	if (MapPath.IsEmpty() || bTravelling)
	{
		return;
	}

	UGameInstance* GameInstance = GetGameInstance();
	if (GameInstance == nullptr)
	{
		return;
	}

	bTravelling = true;
	PendingMap = MapPath;

	ShowScreen();

	// Warm the destination package while the card is on screen.
	if (UAssetManager* Manager = UAssetManager::GetIfInitialized())
	{
		const FString ObjectPath = FString::Printf(TEXT("%s.%s"), *MapPath, *FPaths::GetCleanFilename(MapPath));
		WarmMap = Manager->GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(ObjectPath));
	}

	FTimerManager& Timers = GameInstance->GetTimerManager();
	Timers.SetTimer(TravelTimer, this, &UViceVersaLoadingSubsystem::BeginTravel, 0.45f, false);
	Timers.SetTimer(TimeoutTimer, this, &UViceVersaLoadingSubsystem::HandleTravelTimeout, 20.0f, false);
}

void UViceVersaLoadingSubsystem::ShowScreen()
{
	UGameInstance* GameInstance = GetGameInstance();
	UGameViewportClient* GameViewport = GameInstance ? GameInstance->GetGameViewportClient() : nullptr;
	UClass* ScreenClass = LoadClass<UViceVersaLoadingScreen>(nullptr, ScreenClassPath);
	if (GameViewport == nullptr || ScreenClass == nullptr)
	{
		UE_LOG(LogTemp, Warning,
			TEXT("ViceVersa loading: screen class or viewport missing; travelling without the card"));
		return;
	}

	UViceVersaLoadingScreen* Widget = CreateWidget<UViceVersaLoadingScreen>(GameInstance, ScreenClass);
	if (Widget == nullptr)
	{
		UE_LOG(LogTemp, Warning, TEXT("ViceVersa loading: could not create the card; travelling without it"));
		return;
	}

	Viewport = GameViewport;
	ScreenSlate = Widget->TakeWidget();
	GameViewport->AddViewportWidgetContent(ScreenSlate.ToSharedRef(), 4000);
	Screen = Widget;
	Widget->OnFinished.BindUObject(this, &UViceVersaLoadingSubsystem::HandleScreenFinished);

	FText Chapter;
	FText Title;
	CardForMap(PendingMap, Chapter, Title);
	Widget->BeginLoading(Chapter, Title);
	UE_LOG(LogTemp, Display, TEXT("ViceVersa loading: show %s"), *PendingMap);
}

void UViceVersaLoadingSubsystem::BeginTravel()
{
	UE_LOG(LogTemp, Display, TEXT("ViceVersa loading: travelling to %s"), *PendingMap);
	UGameplayStatics::OpenLevel(GetGameInstance(), FName(*PendingMap));
}

void UViceVersaLoadingSubsystem::HandlePostLoadMap(UWorld* LoadedWorld)
{
	// The travel is over, with or without a card, so the next restart can travel again.
	bTravelling = false;

	if (Screen.IsValid() && LoadedWorld != nullptr
		&& LoadedWorld->WorldType != EWorldType::Editor
		&& LoadedWorld->WorldType != EWorldType::EditorPreview)
	{
		Screen->FinishLoading();
		UE_LOG(LogTemp, Display, TEXT("ViceVersa loading: map ready"));
	}
}

void UViceVersaLoadingSubsystem::HandleScreenFinished()
{
	UGameInstance* GameInstance = GetGameInstance();
	if (GameInstance == nullptr)
	{
		RemoveScreen();
		return;
	}

	// Removing viewport content from inside its own tick is not safe, so wait one tick.
	GameInstance->GetTimerManager().SetTimerForNextTick(
		FTimerDelegate::CreateUObject(this, &UViceVersaLoadingSubsystem::RemoveScreen));
}

void UViceVersaLoadingSubsystem::HandleTravelTimeout()
{
	UE_LOG(LogTemp, Warning, TEXT("ViceVersa loading: the map did not report ready; closing the card"));
	if (Screen.IsValid())
	{
		Screen->AbortLoading();
	}

	// Remove even if the card never ticks, so a failed load cannot leave a stuck screen.
	if (UGameInstance* GameInstance = GetGameInstance())
	{
		GameInstance->GetTimerManager().SetTimerForNextTick(
			FTimerDelegate::CreateUObject(this, &UViceVersaLoadingSubsystem::RemoveScreen));
	}
	else
	{
		RemoveScreen();
	}
}

void UViceVersaLoadingSubsystem::RemoveScreen()
{
	UGameViewportClient* GameViewport = Viewport.Get();
	if (GameViewport != nullptr && ScreenSlate.IsValid())
	{
		GameViewport->RemoveViewportWidgetContent(ScreenSlate.ToSharedRef());
		UE_LOG(LogTemp, Display, TEXT("ViceVersa loading: removed"));
	}

	ScreenSlate.Reset();
	Screen.Reset();
	Viewport.Reset();
	WarmMap.Reset();
	bTravelling = false;

	if (UGameInstance* GameInstance = GetGameInstance())
	{
		GameInstance->GetTimerManager().ClearTimer(TravelTimer);
		GameInstance->GetTimerManager().ClearTimer(TimeoutTimer);
	}
}
