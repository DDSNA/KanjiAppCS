using KanjiApp;
using KanjiApp.Models;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;

namespace KanjiApp.ViewModels;
public class KanjiViewModel : INotifyPropertyChanged
{
    private Kanji _currentKanji;
    public Kanji CurrentKanji
        {
        get => _currentKanji;
        set
        {
            _currentKanji = value;
            OnPropertyChanged();
        }
    }
    public bool IsMeaningVisible
    {
        get => !string.IsNullOrEmpty(CurrentKanji.UserSubmittedMeaning);
    }
    private string UserSubmittedMeaningCorectnessColor 
    {
        get
        {
            if (CurrentKanji == null)
            {
                return "Black"; // Default color if no kanji is set
            }
            return CurrentKanji.UserSubmittedMeaningCorectnessColor;
        }
    }
    private ICommand _submitMeaningCommand;
    private ICommand _resetMeaningCommand;
    public ICommand SubmitMeaningCommand => _submitMeaningCommand;
    public ICommand ResetMeaningCommand => _resetMeaningCommand;

    public string UserSubmittedMeaning
    {
        get
        {
            var result = CurrentKanji?.UserSubmittedMeaning ?? string.Empty;
            System.Diagnostics.Debug.WriteLine($"GET UserSubmittedMeaning: '{result}', IsEmpty: {string.IsNullOrEmpty(result)}");
            return result;
        }
        set
        {
            System.Diagnostics.Debug.WriteLine($"SET UserSubmittedMeaning: '{value}'");
            if (CurrentKanji != null && CurrentKanji.UserSubmittedMeaning != value)
            {
                CurrentKanji.UserSubmittedMeaning = value;
                OnPropertyChanged();

                System.Diagnostics.Debug.WriteLine($"After set - CanExecute should be: {!string.IsNullOrEmpty(value)}");

                // Add debugging for command calls
                System.Diagnostics.Debug.WriteLine("About to call RaiseCanExecuteChanged on SubmitCommand");
                ((RelayCommand)SubmitMeaningCommand).RaiseCanExecuteChanged();

                System.Diagnostics.Debug.WriteLine("About to call RaiseCanExecuteChanged on ResetCommand");
                ((RelayCommand)ResetMeaningCommand).RaiseCanExecuteChanged();

                System.Diagnostics.Debug.WriteLine("Finished calling RaiseCanExecuteChanged");
            }
        }
    }

    private void SubmitMeaning()
    {
        CurrentKanji?.GetUserSubmittedMeaning();
        OnPropertyChanged(nameof(IsMeaningVisible));
        OnPropertyChanged(nameof(UserSubmittedMeaningCorectnessColor));
        OnPropertyChanged(nameof(CurrentKanji));
    }

    private void ResetMeaning()
    {
        if (CurrentKanji != null)
        {
            CurrentKanji.UserSubmittedMeaning = string.Empty;
            OnPropertyChanged(nameof(UserSubmittedMeaning));
            ((RelayCommand)SubmitMeaningCommand).RaiseCanExecuteChanged();
            ((RelayCommand)ResetMeaningCommand).RaiseCanExecuteChanged();
        }
    }

    // INotifyPropertyChanged implementation
    public event PropertyChangedEventHandler PropertyChanged;
    protected virtual void OnPropertyChanged([CallerMemberName] string propertyName = null)
    {
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
    }
    public KanjiViewModel()
    {
        CurrentKanji = new Kanji();
        _submitMeaningCommand = new RelayCommand(SubmitMeaning, () => {
            // Don't capture - evaluate fresh each time
            var currentValue = CurrentKanji?.UserSubmittedMeaning ?? string.Empty;
            var canExecute = !string.IsNullOrEmpty(currentValue);
            System.Diagnostics.Debug.WriteLine($"SubmitCommand CanExecute called: {canExecute} for value: '{currentValue}'");
            return canExecute;
        });

        _resetMeaningCommand = new RelayCommand(ResetMeaning, () => {
            // Don't capture - evaluate fresh each time
            var currentValue = CurrentKanji?.UserSubmittedMeaning ?? string.Empty;
            var canExecute = !string.IsNullOrEmpty(currentValue);
            System.Diagnostics.Debug.WriteLine($"ResetCommand CanExecute called: {canExecute} for value: '{currentValue}'");
            return canExecute;
        });
    }
}
