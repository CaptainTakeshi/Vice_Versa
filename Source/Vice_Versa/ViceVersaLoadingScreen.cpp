#include "ViceVersaLoadingScreen.h"

#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/Image.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"

namespace
{
struct FLoadHint
{
	const TCHAR* Headline;
	const TCHAR* Line;
};

const FLoadHint Hints[] =
{
	{ TEXT("TRAFFIC"), TEXT("Traffic does not brake. Stay off the north lane.") },
	{ TEXT("DRIVING"), TEXT("Press E near a car to get in. Press E again to get out.") },
	{ TEXT("SHELTER"), TEXT("The storm passes in about an hour. The porch stays dry.") },
	{ TEXT("MENU"), TEXT("Press P for the pause menu. Escape works in the full game.") },
	{ TEXT("TOWN"), TEXT("Nobody locks a door here. The coffee table is not yours.") },
	{ TEXT("WEATHER"), TEXT("Rain comes from the sea. Look west before you walk.") },
	{ TEXT("RETRY"), TEXT("Retry Checkpoint returns you to the last checkpoint.") },
	{ TEXT("DRIVING"), TEXT("Hold Space for the handbrake. The sand is soft.") }
};

// Each travel starts on the next plate, so the art changes between loads.
int32 GNextPlate = 0;

constexpr float FadeInSeconds = 0.20f;
constexpr float FadeOutSeconds = 0.30f;
constexpr float ReadyHoldSeconds = 0.65f;
constexpr float BarFillSeconds = 0.30f;
constexpr float HintSeconds = 3.5f;
constexpr float SlideSeconds = 4.5f;
constexpr float WipeSeconds = 0.55f;
constexpr float BoilStepSeconds = 0.09f;
} // namespace

void UViceVersaLoadingScreen::BeginLoading(const FText& InChapter, const FText& InTitle)
{
	Plates.Reset();
	Plates.Add(Plate1);
	Plates.Add(Plate2);
	Plates.Add(Plate3);
	Plates.Add(Plate4);
	Plates.RemoveAll([](const TObjectPtr<UImage>& Plate) { return Plate == nullptr; });

	if (!ArtLayer || !SlideA || !SlideB || !Wipe || !HeaderCard || !Footer || !ChapterLabel
		|| !TitleLabel || !PercentLabel || !LoadBar || !HintCard || !HintTitle || !HintBody
		|| Plates.Num() == 0)
	{
		UE_LOG(LogTemp, Warning,
			TEXT("ViceVersa loading: WBP_LoadingScreen is missing a bound widget; the map still travels"));
		bFinished = true;
		OnFinished.ExecuteIfBound();
		return;
	}

	StartSeconds = FPlatformTime::Seconds();
	ReadySeconds = -1.0;
	AbortSeconds = -1.0;
	WipeStart = -1.0;
	BoilSeconds = StartSeconds;
	SlideStartSeconds = StartSeconds;
	NextSlideSeconds = StartSeconds + SlideSeconds;
	NextHintSeconds = StartSeconds + HintSeconds;
	HintFadeSeconds = StartSeconds;
	HintIndex = -1;
	ShownPercent = -1;
	PlateIndex = GNextPlate % Plates.Num();
	GNextPlate = (GNextPlate + 1) % Plates.Num();
	bPrepared = true;

	SlideA->SetBrush(Plates[PlateIndex]->GetBrush());
	SlideB->SetBrush(Plates[PlateIndex]->GetBrush());
	SlideA->SetRenderOpacity(1.0f);
	SlideB->SetRenderOpacity(0.0f);
	SlideA->SetRenderTransformPivot(FVector2D(0.5, 0.5));
	SlideB->SetRenderTransformPivot(FVector2D(0.5, 0.5));
	SlideA->SetRenderScale(FVector2D(1.02));
	SlideB->SetRenderScale(FVector2D(1.02));
	Wipe->SetRenderTranslation(FVector2D(-420.0f, 0.0f));
	HeaderCard->SetRenderTransformPivot(FVector2D(0.5, 0.5));
	HintCard->SetRenderTransformPivot(FVector2D(0.5, 0.5));

	ChapterLabel->SetText(InChapter);
	TitleLabel->SetText(InTitle);
	LoadBar->SetPercent(0.0f);
	PercentLabel->SetText(FText::FromString(TEXT("0%")));

	ShowHint();
	SetRenderOpacity(0.0f);
	SetVisibility(ESlateVisibility::HitTestInvisible);
}

void UViceVersaLoadingScreen::FinishLoading()
{
	if (!bPrepared || bFinished || ReadySeconds >= 0.0)
	{
		return;
	}

	ReadySeconds = FPlatformTime::Seconds();
}

void UViceVersaLoadingScreen::AbortLoading()
{
	if (!bPrepared || bFinished || AbortSeconds >= 0.0)
	{
		return;
	}

	AbortSeconds = FPlatformTime::Seconds();
}

void UViceVersaLoadingScreen::ShowHint()
{
	HintIndex = (HintIndex + 1) % static_cast<int32>(UE_ARRAY_COUNT(Hints));
	HintTitle->SetText(FText::FromString(Hints[HintIndex].Headline));
	HintBody->SetText(FText::FromString(Hints[HintIndex].Line));
	HintCard->SetRenderOpacity(0.0f);
}

void UViceVersaLoadingScreen::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (!bPrepared || bFinished)
	{
		return;
	}

	const double Now = FPlatformTime::Seconds();
	const float Elapsed = static_cast<float>(Now - StartSeconds);

	float Overall = FMath::Clamp(Elapsed / FadeInSeconds, 0.0f, 1.0f);

	if (AbortSeconds >= 0.0)
	{
		const float AbortT = static_cast<float>(Now - AbortSeconds);
		Overall = FMath::Min(Overall, FMath::Clamp(1.0f - AbortT / 0.25f, 0.0f, 1.0f));
		if (AbortT >= 0.25f)
		{
			FinishNow();
			return;
		}
	}

	if (ReadySeconds >= 0.0)
	{
		const float ReadyT = static_cast<float>(Now - ReadySeconds);
		const float Fade = FMath::Clamp(1.0f - (ReadyT - (BarFillSeconds + ReadyHoldSeconds)) / FadeOutSeconds, 0.0f, 1.0f);
		Overall = FMath::Min(Overall, Fade);
		if (ReadyT >= BarFillSeconds + ReadyHoldSeconds + FadeOutSeconds)
		{
			FinishNow();
			return;
		}
	}

	SetRenderOpacity(Overall);

	// The bar eases to 90 percent while the map works, and only the map makes it 100.
	float Progress = 0.0f;
	if (ReadySeconds < 0.0)
	{
		const float P = FMath::Clamp(Elapsed / 2.6f, 0.0f, 1.0f);
		Progress = (1.0f - FMath::Pow(1.0f - P, 3.0f)) * 0.9f;
	}
	else
	{
		const float P = FMath::Clamp(static_cast<float>(Now - ReadySeconds) / BarFillSeconds, 0.0f, 1.0f);
		Progress = 0.9f + 0.1f * P;
	}
	LoadBar->SetPercent(Progress);

	const int32 Percent = FMath::Clamp(FMath::RoundToInt(Progress * 100.0f), 1, 100);
	if (Percent != ShownPercent)
	{
		ShownPercent = Percent;
		PercentLabel->SetText(FText::FromString(FString::Printf(TEXT("%d%%"), Percent)));
	}

	// Stop-motion paper boil: the whole sheet steps a pixel or two.
	if (Now - BoilSeconds > BoilStepSeconds)
	{
		BoilSeconds = Now;
		const float JX = FMath::FRandRange(-1.6f, 1.6f);
		const float JY = FMath::FRandRange(-1.6f, 1.6f);
		const float R = FMath::FRandRange(-0.18f, 0.18f);
		ArtLayer->SetRenderTranslation(FVector2D(JX, JY));
		HeaderCard->SetRenderTranslation(FVector2D(JX * 0.7f, JY * 0.7f));
		HeaderCard->SetRenderTransformAngle(-1.0f + R);
		Footer->SetRenderTranslation(FVector2D(JX * 0.4f, JY * 0.3f));
		HintCard->SetRenderTranslation(FVector2D(JX * 0.5f, JY * 0.5f));
		HintCard->SetRenderTransformAngle(1.1f + R);
	}

	// Slow push-in on the plate. The plates are 1.85:1, so a wider screen scales
	// the art up evenly and crops it instead of stretching the palms and cars.
	const FVector2D ViewSize = MyGeometry.GetLocalSize();
	const float ArtAspect = 1392.0f / 752.0f;
	const float ViewAspect = ViewSize.Y > 0.0 ? static_cast<float>(ViewSize.X / ViewSize.Y) : ArtAspect;
	const float Cover = FMath::Max(1.0f, ViewAspect / ArtAspect);
	const float Age = static_cast<float>(Now - SlideStartSeconds);
	const float Zoom = (1.02f + 0.06f * FMath::Clamp(Age / 11.0f, 0.0f, 1.0f)) * Cover;
	SlideA->SetRenderScale(FVector2D(Zoom));
	SlideB->SetRenderScale(FVector2D(Zoom));

	// A new plate slides in under a strip of torn paper.
	if (WipeStart < 0.0 && Now >= NextSlideSeconds && Plates.Num() > 1)
	{
		WipeStart = Now;
		WipeSpan = FMath::Max(640.0f, static_cast<float>(MyGeometry.GetLocalSize().X));
		const int32 Next = (PlateIndex + 1) % Plates.Num();
		SlideB->SetBrush(Plates[Next]->GetBrush());
		SlideB->SetRenderOpacity(0.0f);
	}

	if (WipeStart >= 0.0)
	{
		const float U = FMath::Clamp(static_cast<float>((Now - WipeStart) / WipeSeconds), 0.0f, 1.0f);
		SlideA->SetRenderOpacity(1.0f - U);
		SlideB->SetRenderOpacity(U);
		if (Wipe)
		{
			Wipe->SetRenderTranslation(FVector2D(FMath::Lerp(-420.0f, WipeSpan + 420.0f, U), 0.0f));
		}

		if (U >= 1.0f)
		{
			PlateIndex = (PlateIndex + 1) % Plates.Num();
			SlideA->SetBrush(Plates[PlateIndex]->GetBrush());
			SlideA->SetRenderOpacity(1.0f);
			SlideB->SetRenderOpacity(0.0f);
			if (Wipe)
			{
				Wipe->SetRenderTranslation(FVector2D(-420.0f, 0.0f));
			}
			WipeStart = -1.0;
			SlideStartSeconds = Now;
			NextSlideSeconds = Now + SlideSeconds;
		}
	}

	// Tips change with a short paper fade.
	if (Now >= NextHintSeconds)
	{
		ShowHint();
		HintFadeSeconds = Now;
		NextHintSeconds = Now + HintSeconds;
	}
	HintCard->SetRenderOpacity(FMath::Clamp(static_cast<float>((Now - HintFadeSeconds) / 0.30f), 0.0f, 1.0f));
}

void UViceVersaLoadingScreen::FinishNow()
{
	if (bFinished)
	{
		return;
	}

	bFinished = true;
	SetVisibility(ESlateVisibility::Collapsed);
	OnFinished.ExecuteIfBound();
}
