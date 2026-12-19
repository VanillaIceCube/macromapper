# 🥗 MacroMapper

**A source-aware nutrition and activity tracker**

MacroMapper is a personal nutrition tracker inspired by MyFitnessPal's quick
daily logging. Log food manually or describe a meal, review an editable AI
estimate with sources, and decide what enters your private diary. Food logging,
the reusable catalog, and AI meal review are available today. Activity tracking
and goals are planned. The app provides nutrition information rather than
medical or prescriptive dietary advice.

This JudeVerse app shares its [FullStackTemplate](https://github.com/VanillaIceCube/fullstack-template) foundation with [Notoli](https://github.com/VanillaIceCube/notoli) and [Mera Mera no Mi Chest](https://github.com/VanillaIceCube/mera-mera-no-mi-chest).

## 🎬 Demo

https://github.com/user-attachments/assets/1826d0be-a377-4e01-b717-4e6ab733ca91

[Latest Release](https://github.com/VanillaIceCube/macromapper/releases/latest)

## ✨ Features

- Log meals by hand, edit portions, and see daily calories and macros in your private diary.
- Describe a restaurant order, adjust the AI estimate, and check its sources and confidence before saving.
- Build meals from reusable foods and recipes, then open a saved meal to see its ingredients.
- New AI food estimates enter the public catalog. Your diary, proposal text and edits to logged portions stay private. Manual creation requires a visibility choice. Only homemade foods support Private. [Food and meal API](backend/README.md#food-catalog-api)
- Manage your account, recover a password by email, and check notifications.
- Connect an MCP client to read your diary or log meals with the permissions you grant.

## 🔍 Feature Highlights

<details open>
<summary><strong>Adjust a Restaurant Order</strong></summary>

Add an extra scoop of guacamole to a California burrito and review the new portions before saving. This demo uses sample AI responses and illustrative confidence scores.

<a href="https://github.com/user-attachments/assets/6b9be7d0-d1b3-4b80-a03c-fe7e2c4179f1"><img src="https://github.com/user-attachments/assets/6b9be7d0-d1b3-4b80-a03c-fe7e2c4179f1" width="900" alt="The saved California burrito shows 84% confidence, estimated portions and its Taco Stand menu source."></a>

</details>

<details>
<summary><strong>Check the Nutrition Source</strong></summary>

Open a saved Double-Double and follow its source to the restaurant’s published nutrition table.

<a href="https://github.com/user-attachments/assets/7c8f7ff4-a450-4cbd-9b57-7cd417a68c31"><img src="https://github.com/user-attachments/assets/7c8f7ff4-a450-4cbd-9b57-7cd417a68c31" width="900" alt="MacroMapper shows 99% confidence for the Double-Double with onion and links directly to In-N-Out Burger’s nutrition information."></a>

</details>

<details>
<summary><strong>Build a Meal on Your Phone</strong></summary>

Choose foods from the catalog, switch to Your Meal to review the portions and total, then save the plate to your diary.

<a href="https://github.com/user-attachments/assets/4313c884-9fde-4e3d-9629-e331c929247b"><img src="https://github.com/user-attachments/assets/4313c884-9fde-4e3d-9629-e331c929247b" width="260" alt="The mobile Find food tab lists beef bulgogi, grilled galbi, steamed rice and kimchi with tap-to-add buttons."></a> <a href="https://github.com/user-attachments/assets/c0d6ca4b-4959-4646-9cfd-8c3ddf82031d"><img src="https://github.com/user-attachments/assets/c0d6ca4b-4959-4646-9cfd-8c3ddf82031d" width="260" alt="The mobile Your meal tab shows the four selected BBQ foods and a 680 kcal total before saving."></a>

</details>

## 🚀 Tech Stack

- **Frontend:** React, Vite, and Material UI.
- **Backend:** Django REST Framework and JWT authentication.
- **Development and Hosting:** Docker, Nginx, and GitHub Actions.

## 📚 Documentation

- **[Architecture](docs/ARCHITECTURE.md):** See how the components fit together.
- **[Agent guide](AGENTS.md):** Follow the working agreements.
- **[Backend](backend/README.md):** Explore the APIs.
- **[MCP](backend/apps/mcp/README.md):** Explore the tools and permissions.
- **[Frontend](frontend/README.md):** Build and test the UI.
- **[Deployment](deploy/README.md):** Run Docker locally and release the app.
- **[Tickets](docs/TICKETS.md):** Write and update tickets.
- **[Setup](docs/SETUP.md):** Configure the repository.
- **[Workflows](docs/WORKFLOWS.md):** Follow the pipelines.
- **[Maintenance](docs/MAINTENANCE.md):** Maintain the automation.
- **[Changelog](CHANGELOG.md):** See what changed.

## ✍️ A Note from the Author

> First and foremost, I created this application because I wanted a Calorie Counting App. I used to use MyFitnessPal, but I wanted something AI-Powered, and all options were like $20 bucks a month. I also didn't want to take pictures of my food? I mean I feel like that would just give you the worst estimate of all time.
>
> I had a vision where you'd write up a description then it would do it's best to fact check it against the internet. Like if I said I wanted a double double animal style with no lettuce (this is an example, I love lettuce) from inn-n-out, it would go to the internet and find the double double facts, find the animal style if it can, then break it down into components, and then remove the lettuce. And that info would be available for everyone in the application, with confidence level, the actual source, and a provenance marking.
>
> Outside of that, I mean my goal was to get a good personal use application that utilized generative AI in a manner that you could trust and audit it.

## 📜 License

[Modified MIT License (Non-Commercial Use Only)](LICENSE.md).
Commercial use requires separate permission from the copyright holder.
