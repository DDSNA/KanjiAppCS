using System.Diagnostics;

namespace KanjiApp.Models
{
    public class Kanji(string character = "年", string meaning = "This year" , int id = 0)
    {
        public int Id { get; set; } = id; // Default to 0 if not provided
                                          // maybe not string?
        public string Character { get; set; } = character;
        public string Meaning { get; set; } = meaning;
        public string UserSubmittedMeaning { get; set; } = string.Empty;
        public string UserSubmittedMeaningCorectnessColor { get; set; } = "Black"; // Default to Black, can be changed based on correctness
        private bool _isMeaningVisible;
        public bool IsMeaningVisible
        {
            get => _isMeaningVisible;
            set
            {
                if (value == _isMeaningVisible) return;
                _isMeaningVisible = value;
            }
        }
        public void Display()
        {
            Console.WriteLine($"Kanji: {Character}, Meaning: {Meaning}");
            Debug.WriteLine($"Kanji: {Character}, Meaning: {Meaning}");
        }
        public void GetUserSubmittedMeaning()
        {
            if (!string.IsNullOrEmpty(UserSubmittedMeaning))
            {
                Console.WriteLine($"User Submitted Meaning: {UserSubmittedMeaning}");
                CheckUserSubmittedMeaningValidity(UserSubmittedMeaning, Meaning);
                this.IsMeaningVisible = !string.IsNullOrEmpty(UserSubmittedMeaning);
                Debug.WriteLine($"User Submitted Meaning: {UserSubmittedMeaning}");

            }
            else
            {
                Console.WriteLine("No user submitted meaning available.");
                Debug.WriteLine("No user submitted meaning available.");
            }
        }
        private void CheckUserSubmittedMeaningValidity(string UserSubmittedMeaning, string Meaning)
        {
            if (!string.IsNullOrEmpty(UserSubmittedMeaning))
            {
                string trimmedUserSubmittedMeaning = UserSubmittedMeaning.Trim();
                string trimmedMeaning = Meaning.Trim();
                this.UserSubmittedMeaningCorectnessColor = trimmedUserSubmittedMeaning.Equals(trimmedMeaning, StringComparison.OrdinalIgnoreCase) ? "Green" : "Red";
            }
            else
            {
                UserSubmittedMeaningCorectnessColor = "Red";
            }
        }
    }
}
